"""AI Router & Multi-provider LLM orchestration service."""
import os
import asyncio
import re
import json
import time
import hashlib
import logging
from typing import List, Optional, Dict, Any

import httpx
from fastapi import HTTPException
from sqlalchemy.orm import Session

from services.latex_guard import sanitize_latex, validate_latex
from services.pdf_normalizer import normalize_and_audit_pdf_questions

from services.ai_config import (
    GEMINI_CHAT_MODEL, GEMINI_CHAT_FALLBACK_MODEL,
    GEMINI_VISION_MODEL, GEMINI_VISION_FALLBACK_MODEL,
    GROQ_CHAT_MODEL, GROQ_CHAT_FALLBACK_MODEL,
    OPENROUTER_CHAT_MODEL, OPENROUTER_VISION_MODEL,
    AI_CHAT_SEMAPHORE, AI_VISION_SEMAPHORE,
    AI_CHAT_QUEUE_WAIT_SECONDS, AI_VISION_QUEUE_WAIT_SECONDS,
    VISION_MAX_OUTPUT_TOKENS, VISION_TOTAL_BUDGET_SECONDS,
    VISION_PROVIDER_TIMEOUT_SECONDS, VISION_HTTP_TIMEOUT_SECONDS,
)


def _app_db_deps():
    # Lazy import breaks the app.py <-> services/ai_router.py circular import at startup.
    from app import AICachedResponse, get_secret_setting, get_setting
    return AICachedResponse, get_secret_setting, get_setting


class AIRouter:
    """
    Tự động chọn model tối ưu cho từng tác vụ (Đọc PDF Vision, Giải Toán/Logic, Giải Ngôn ngữ)
    và tự động chuyển sang provider kế tiếp trong hàng chờ nếu gặp lỗi 503/429/Timeout.
    """

    @staticmethod
    def get_keys(db: Session) -> dict:
        _, get_secret_setting, get_setting = _app_db_deps()
        return {
            "gemini": get_secret_setting(db, "gemini_api_key"),
            "groq": get_secret_setting(db, "groq_api_key"),
            "openrouter": get_secret_setting(db, "openrouter_api_key"),
            "xkiro": get_secret_setting(db, "xkiro_api_key"),
            "xkiro_base_url": get_setting(db, "xkiro_base_url", "https://api.xkiro.com/v1").rstrip("/"),
            "xkiro_model": get_setting(db, "xkiro_model", "google/gemini-3.8-flash"),
        }

    @staticmethod
    async def call_gemini(
        api_key: str, model: str, prompt: str,
        images_b64: List[str] = None, json_mode: bool = False,
        request_timeout_seconds: Optional[float] = None,
        max_output_tokens: Optional[int] = None
    ) -> str:
        if not api_key:
            raise ValueError("Chưa cấu hình Gemini API Key")
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        headers = {"x-goog-api-key": api_key}
        parts = [{"text": prompt}]
        if images_b64:
            for img in images_b64:
                clean_b64 = img.split(",", 1)[-1] if "," in img else img
                mime = "image/jpeg"
                if img.startswith("data:image/webp"):
                    mime = "image/webp"
                elif img.startswith("data:image/png"):
                    mime = "image/png"
                parts.append({"inline_data": {"mime_type": mime, "data": clean_b64}})

        payload: Dict[str, Any] = {
            "contents": [{"parts": parts}],
            "generationConfig": {"temperature": 0.2}
        }
        if images_b64:
            payload["generationConfig"]["maxOutputTokens"] = VISION_MAX_OUTPUT_TOKENS
        elif max_output_tokens is not None:
            payload["generationConfig"]["maxOutputTokens"] = max(128, int(max_output_tokens))
        if json_mode:
            payload["generationConfig"]["responseMimeType"] = "application/json"

        request_timeout = float(request_timeout_seconds or 32.0)
        async with httpx.AsyncClient(timeout=httpx.Timeout(request_timeout, connect=min(10.0, request_timeout))) as client:
            resp = await client.post(url, headers=headers, json=payload)
            if resp.status_code == 503:
                # 503 is a temporary high-demand spike on Gemini; brief pause and retry once
                await asyncio.sleep(2.0)
                resp = await client.post(url, headers=headers, json=payload)
            if resp.status_code != 200:
                raise RuntimeError(f"Gemini {model} HTTP {resp.status_code}: {resp.text[:200]}")
            data = resp.json()
            candidates = data.get("candidates") or []
            if candidates and candidates[0].get("finishReason") == "MAX_TOKENS":
                raise RuntimeError(f"Gemini {model} đã chạm giới hạn output token; hãy giảm số trang mỗi batch hoặc tăng VISION_MAX_OUTPUT_TOKENS.")
            if not candidates:
                feedback = data.get("promptFeedback") or {}
                raise RuntimeError(f"Gemini không trả về candidate: {feedback}")
            parts_out = candidates[0].get("content", {}).get("parts", [])
            answer = "\n".join(part.get("text", "") for part in parts_out if part.get("text"))
            if not answer.strip():
                raise RuntimeError("Gemini trả về nội dung rỗng hoặc không phải văn bản.")
            return answer

    @staticmethod
    async def call_openai_compatible(
        base_url: str,
        api_key: str,
        model: str,
        prompt: str,
        images_b64: List[str] = None,
        extra_headers: dict = None,
        json_mode: bool = False,
        max_tokens: Optional[int] = None,
        request_timeout_seconds: Optional[float] = None
    ) -> str:
        if not api_key:
            raise ValueError(f"Chưa cấu hình API Key cho {base_url}")
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json"
        }
        if extra_headers:
            headers.update(extra_headers)

        if images_b64:
            content = [{"type": "text", "text": prompt}]
            for img in images_b64:
                url_str = img if img.startswith("data:") else f"data:image/jpeg;base64,{img}"
                content.append({"type": "image_url", "image_url": {"url": url_str}})
            messages = [{"role": "user", "content": content}]
        else:
            messages = [{"role": "user", "content": prompt}]

        payload = {
            "model": model,
            "messages": messages,
            "temperature": 0.2
        }
        token_limit_field = "max_completion_tokens" if "openrouter.ai" in base_url.lower() else "max_tokens"
        if max_tokens is not None:
            val = max(1, int(max_tokens))
            if "openrouter.ai" in base_url.lower() and val > 1200:
                val = 1200
            payload[token_limit_field] = val
        elif "openrouter.ai" in base_url.lower():
            # OpenRouter reserves upfront credit for 65k tokens by default when omitted.
            # Default to 1200 tokens to preserve credits on low balance accounts:
            payload[token_limit_field] = 1200
        if json_mode:
            payload["response_format"] = {"type": "json_object"}
        request_timeout = float(request_timeout_seconds or 32.0)
        async with httpx.AsyncClient(timeout=httpx.Timeout(request_timeout, connect=min(10.0, request_timeout))) as client:
            resp = await client.post(f"{base_url}/chat/completions", headers=headers, json=payload)
            # OpenRouter may reject a request when its default max-token reservation
            # is larger than the account's remaining credit. Retry once with the affordable budget.
            if resp.status_code == 402:
                body_text = resp.text or ""
                affordable_match = re.search(r"can only afford\s+([\d,]+)(?:\s+tokens)?", body_text, re.IGNORECASE)
                if affordable_match:
                    affordable = int(affordable_match.group(1).replace(",", ""))
                    reduced = max(256, int(affordable * 0.85))
                    payload[token_limit_field] = reduced
                    resp = await client.post(f"{base_url}/chat/completions", headers=headers, json=payload)
            if resp.status_code != 200:
                error_text = (resp.text or "").strip().replace("\n", " ")
                raise RuntimeError(f"{model} HTTP {resp.status_code}: {error_text[:700] or 'Nhà cung cấp không trả nội dung lỗi.'}")
            data = resp.json()
            choices = data.get("choices") or []
            if not choices:
                raise RuntimeError(f"{model} không trả về choices hợp lệ.")
            finish_reason = choices[0].get("finish_reason")
            if finish_reason in {"length", "max_tokens"}:
                raise RuntimeError(f"{model} đã chạm giới hạn output token; JSON có thể bị cắt. Hãy thử batch ít trang hơn.")
            content = choices[0].get("message", {}).get("content")
            if isinstance(content, list):
                content = "\n".join(
                    item.get("text", "") for item in content if isinstance(item, dict)
                )
            if not isinstance(content, str) or not content.strip():
                raise RuntimeError(f"{model} trả về nội dung rỗng hoặc không phải văn bản.")
            return content

    @staticmethod
    async def call_openai_compatible_stream(
        base_url: str,
        api_key: str,
        model: str,
        prompt: str,
        max_tokens: Optional[int] = 900,
        request_timeout_seconds: Optional[float] = 10.0,
        on_chunk=None,
    ) -> str:
        """Stream text deltas from an OpenAI-compatible provider to the room."""
        if not api_key:
            raise ValueError(f"Chưa cấu hình API Key cho {base_url}")
        headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
        payload = {
            "model": model,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.2,
            "stream": True,
        }
        token_limit_field = "max_completion_tokens" if "openrouter.ai" in base_url.lower() else "max_tokens"
        if max_tokens is not None:
            val = max(1, int(max_tokens))
            if "openrouter.ai" in base_url.lower() and val > 1200:
                val = 1200
            payload[token_limit_field] = val
        elif "openrouter.ai" in base_url.lower():
            payload[token_limit_field] = 1200
        timeout = float(request_timeout_seconds or 10.0)
        chunks = []
        async with httpx.AsyncClient(timeout=httpx.Timeout(timeout, connect=min(10.0, timeout))) as client:
            async with client.stream("POST", f"{base_url}/chat/completions", headers=headers, json=payload) as resp:
                if resp.status_code != 200:
                    body = (await resp.aread()).decode("utf-8", errors="replace")
                    raise RuntimeError(f"{model} HTTP {resp.status_code}: {body[:600]}")
                async for line in resp.aiter_lines():
                    if not line.startswith("data:"):
                        continue
                    data_line = line[5:].strip()
                    if not data_line or data_line == "[DONE]":
                        continue
                    try:
                        packet = json.loads(data_line)
                    except json.JSONDecodeError:
                        continue
                    choices = packet.get("choices") or []
                    if not choices:
                        continue
                    finish_reason = choices[0].get("finish_reason")
                    if finish_reason in {"length", "max_tokens"}:
                        raise RuntimeError(f"{model} đã chạm giới hạn output token trong luồng streaming.")
                    delta = (choices[0].get("delta") or {}).get("content")
                    if isinstance(delta, list):
                        delta = "".join(item.get("text", "") for item in delta if isinstance(item, dict))
                    if isinstance(delta, str) and delta:
                        chunks.append(delta)
                        if on_chunk:
                            await on_chunk(delta)
        result = "".join(chunks).strip()
        if not result:
            raise RuntimeError(f"{model} trả về nội dung rỗng trong luồng streaming.")
        return result

    @staticmethod
    async def _finalize_tutor_reply(
        raw_reply: str,
        original_prompt: str,
        retry_call,
        deadline: float,
        provider_timeout: float,
        on_chunk=None,
        on_reset=None,
        chunks_sent: int = 0,
    ) -> str:
        """Sanitize LaTeX, validate syntax, and run at most one silent retry on errors."""
        raw_stripped = raw_reply.strip()
        cleaned = sanitize_latex(raw_stripped)
        errs = validate_latex(cleaned)
        if errs:
            remaining = deadline - time.monotonic()
            if remaining > 2.5:
                repair_prompt = (
                    f"{original_prompt}\n\n"
                    "[LỖI ĐỊNH DẠNG LATEX CẦN SỬA NGAY]\n"
                    f"Câu trả lời trước bị lỗi cú pháp KaTeX: {'; '.join(errs[:3])}.\n"
                    "Hãy xuất lại toàn bộ câu trả lời với công thức LaTeX hợp lệ cho KaTeX "
                    "(đóng đủ {} và delimiter $...$ / $$...$$, không dùng \\begin{align})."
                )
                try:
                    retried = await asyncio.wait_for(
                        retry_call(repair_prompt),
                        timeout=min(provider_timeout, remaining),
                    )
                    if retried and retried.strip():
                        retried_clean = sanitize_latex(retried.strip())
                        if len(validate_latex(retried_clean)) < len(errs):
                            cleaned = retried_clean
                except Exception:
                    pass
        if on_chunk and chunks_sent > 0 and cleaned != raw_stripped and on_reset:
            try:
                await on_reset()
                await on_chunk(cleaned)
            except Exception:
                pass
        return cleaned

    @classmethod
    async def ask_tutor(
        cls,
        db: Optional[Session],
        section: str,
        prompt: str,
        fast_mode: bool = False,
        on_chunk=None,
        on_reset=None,
        images_b64: Optional[List[str]] = None,
        keys: Optional[dict] = None
    ) -> dict:
        """Route tutor requests with bounded fallback, optional vision images, and optional streamed Coop output.

        Coop fast mode shortens provider deadlines and output size. Compatible providers
        stream tokens to the room; calls are still sequential, never speculative/parallel.
        """
        # Kiểm tra Cache nếu db khả dụng và không đính kèm ảnh (để tiết kiệm quota & độ trễ)
        cache_key = None
        if db is not None and not images_b64:
            AICachedResponse, _, _ = _app_db_deps()
            prompt_hash = hashlib.sha256(f"{section}::{prompt}".encode("utf-8")).hexdigest()
            cache_key = prompt_hash
            cached = db.query(AICachedResponse).filter(AICachedResponse.cache_key == cache_key).first()
            if cached and cached.reply:
                if on_chunk:
                    await on_chunk(cached.reply)
                return {"reply": cached.reply, "provider": f"{cached.provider} (cached)"}

        if keys is None:
            if db is not None:
                keys = cls.get_keys(db)
            else:
                keys = {
                    "gemini": os.getenv("GEMINI_API_KEY", ""),
                    "groq": os.getenv("GROQ_API_KEY", ""),
                    "openrouter": os.getenv("OPENROUTER_API_KEY", ""),
                    "xkiro": os.getenv("XKIRO_API_KEY", ""),
                    "xkiro_base_url": os.getenv("XKIRO_BASE_URL", "https://api.xkiro.com/v1").rstrip("/"),
                    "xkiro_model": os.getenv("XKIRO_MODEL", "google/gemini-3.8-flash")
                }
        provider_timeout = 9.0 if fast_mode else 18.0
        max_tokens = 900 if fast_mode else None
        request_timeout = 10.0 if fast_mode else 32.0

        def compatible_call(label, base_url, api_key, model):
            normal = lambda p=prompt: cls.call_openai_compatible(
                base_url, api_key, model, p, images_b64=images_b64,
                max_tokens=max_tokens, request_timeout_seconds=request_timeout
            )
            streamed = lambda callback: cls.call_openai_compatible_stream(
                base_url, api_key, model, prompt,
                max_tokens=max_tokens or 900, request_timeout_seconds=request_timeout,
                on_chunk=callback
            )
            return (label, normal, streamed)

        def gemini_call(model):
            normal = lambda p=prompt: cls.call_gemini(
                keys["gemini"], model, p, images_b64=images_b64,
                request_timeout_seconds=request_timeout,
                max_output_tokens=max_tokens
            )
            return (f"Gemini • {model}", normal, None)

        groq_primary = compatible_call(f"Groq • {GROQ_CHAT_MODEL}", "https://api.groq.com/openai/v1", keys["groq"], GROQ_CHAT_MODEL)
        groq_fallback = compatible_call(f"Groq • {GROQ_CHAT_FALLBACK_MODEL}", "https://api.groq.com/openai/v1", keys["groq"], GROQ_CHAT_FALLBACK_MODEL)
        gemini_primary = gemini_call(GEMINI_CHAT_MODEL)
        gemini_fallback = gemini_call(GEMINI_CHAT_FALLBACK_MODEL)
        xkiro_provider = compatible_call(f"xKiro • {keys['xkiro_model']}", keys["xkiro_base_url"], keys["xkiro"], keys["xkiro_model"])
        openrouter_provider = compatible_call(f"OpenRouter • {OPENROUTER_CHAT_MODEL}", "https://openrouter.ai/api/v1", keys["openrouter"], OPENROUTER_CHAT_MODEL)
        if images_b64:
            # When images are attached, prioritize multimodal vision models (Gemini, OpenRouter Vision)
            openrouter_vision = compatible_call(f"OpenRouter • {OPENROUTER_VISION_MODEL}", "https://openrouter.ai/api/v1", keys["openrouter"], OPENROUTER_VISION_MODEL)
            queue = [gemini_primary, gemini_fallback, openrouter_vision, xkiro_provider]
            configured = {
                "Groq": bool(keys["groq"]),
                "Gemini": bool(keys["gemini"]),
                "xKiro": bool(keys["xkiro"]),
                "OpenRouter": bool(keys["openrouter"]),
            }
            queue = [item for item in queue if configured.get(item[0].split(" • ", 1)[0], False)]
        elif fast_mode:
            # Prefer providers that can stream to the room before non-streaming Gemini.
            # Try the section-preferred Groq model first, then independent providers,
            # and only then the alternate Groq/Gemini models as fallbacks.
            if section in {"Toán học", "Tư duy khoa học"}:
                queue = [groq_fallback, xkiro_provider, openrouter_provider, groq_primary, gemini_primary, gemini_fallback]
            else:
                queue = [groq_primary, xkiro_provider, openrouter_provider, groq_fallback, gemini_primary, gemini_fallback]
            configured = {
                "Groq": bool(keys["groq"]),
                "Gemini": bool(keys["gemini"]),
                "xKiro": bool(keys["xkiro"]),
                "OpenRouter": bool(keys["openrouter"]),
            }
            queue = [item for item in queue if configured.get(item[0].split(" • ", 1)[0], False)]
        elif section in {"Toán học", "Tư duy khoa học"}:
            queue = [groq_fallback, groq_primary, gemini_primary, xkiro_provider, gemini_fallback, openrouter_provider]
        else:
            queue = [groq_primary, gemini_primary, groq_fallback, xkiro_provider, gemini_fallback, openrouter_provider]

        errors = []
        total_budget = 30.0 if fast_mode else 55.0
        queue_wait = 4.0 if fast_mode else float(AI_CHAT_QUEUE_WAIT_SECONDS)
        deadline = time.monotonic() + total_budget
        remaining = deadline - time.monotonic()
        try:
            await asyncio.wait_for(AI_CHAT_SEMAPHORE.acquire(), timeout=min(queue_wait, remaining))
        except asyncio.TimeoutError:
            raise HTTPException(
                status_code=503,
                detail=f"Hàng chờ AI đang quá tải. Hãy thử lại sau tối đa {int(queue_wait)} giây."
            )

        try:
            for provider_label, normal_call, stream_call in queue:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    errors.append(f"Đã hết ngân sách thời gian cho hàng chờ AI ({int(total_budget)} giây).")
                    break
                chunks_sent = 0
                async def provider_chunk(chunk):
                    nonlocal chunks_sent
                    chunks_sent += 1
                    if on_chunk:
                        await on_chunk(chunk)
                try:
                    if fast_mode and on_chunk and stream_call:
                        call = stream_call(provider_chunk)
                    else:
                        call = normal_call()
                    answer_text = await asyncio.wait_for(call, timeout=min(provider_timeout, remaining))
                    if answer_text and answer_text.strip():
                        reply_cleaned = await cls._finalize_tutor_reply(
                            answer_text, prompt, normal_call, deadline, provider_timeout,
                            on_chunk=on_chunk, on_reset=on_reset, chunks_sent=chunks_sent
                        )
                        if db is not None and cache_key:
                            AICachedResponse, _, _ = _app_db_deps()
                            try:
                                db.add(AICachedResponse(
                                    cache_key=cache_key,
                                    section=section,
                                    provider=provider_label,
                                    reply=reply_cleaned
                                ))
                                db.commit()
                            except Exception:
                                db.rollback()
                        return {"reply": reply_cleaned, "provider": provider_label}
                except Exception as e:
                    # Some OpenAI-compatible gateways accept chat completions but do not
                    # implement SSE. Retry that same provider once without streaming only
                    # for an explicit unsupported/empty-stream response and only if no
                    # content was exposed to the room.
                    error_text = str(e).lower()
                    stream_not_supported = any(marker in error_text for marker in (
                        "http 400", "http 404", "http 405", "http 415", "http 422",
                        "nội dung rỗng trong luồng streaming",
                    ))
                    if fast_mode and stream_call and chunks_sent == 0 and stream_not_supported:
                        retry_remaining = deadline - time.monotonic()
                        if retry_remaining > 0:
                            try:
                                fallback_answer = await asyncio.wait_for(
                                    normal_call(), timeout=min(provider_timeout, retry_remaining)
                                )
                                if fallback_answer and fallback_answer.strip():
                                    reply_cleaned = await cls._finalize_tutor_reply(
                                        fallback_answer, prompt, normal_call, deadline, provider_timeout
                                    )
                                    if db is not None and cache_key:
                                        AICachedResponse, _, _ = _app_db_deps()
                                        try:
                                            db.add(AICachedResponse(
                                                cache_key=cache_key,
                                                section=section,
                                                provider=provider_label,
                                                reply=reply_cleaned
                                            ))
                                            db.commit()
                                        except Exception:
                                            db.rollback()
                                    return {"reply": reply_cleaned, "provider": provider_label}
                            except Exception as fallback_error:
                                errors.append(f"{provider_label} non-stream fallback: {str(fallback_error)[:220]}")
                    # If a streamed provider failed after partial output, clear that draft
                    # before trying the next provider so the final reply is never mixed.
                    if chunks_sent and on_reset:
                        try:
                            await on_reset()
                        except Exception:
                            pass
                    if isinstance(e, (asyncio.TimeoutError, httpx.TimeoutException)):
                        reason = "hết thời gian chờ phản hồi (timeout)"
                    elif isinstance(e, httpx.RequestError):
                        reason = f"lỗi kết nối {type(e).__name__}: {str(e) or 'không có chi tiết'}"
                    else:
                        reason = str(e).strip() or f"{type(e).__name__} (không có thông báo chi tiết)"
                    errors.append(f"{provider_label}: {reason}")
                    continue
        finally:
            AI_CHAT_SEMAPHORE.release()

        if not queue:
            logging.getLogger("uvicorn.error").warning("AI tutor called with no configured provider API keys.")
            raise HTTPException(
                status_code=503,
                detail="Hệ thống AI chưa được cấu hình API Key. Vui lòng liên hệ quản trị viên."
            )
        logging.getLogger("uvicorn.error").warning("AI tutor all providers failed: %s", " | ".join(errors))
        raise HTTPException(
            status_code=503,
            detail="Trợ lý AI hiện đang bận hoặc gặp sự cố kết nối. Vui lòng thử lại sau ít phút."
        )

    @classmethod
    async def parse_pdf_chunk(
        cls,
        db: Session,
        raw_text: str,
        page_images_b64: List[str],
        page_numbers: List[int],
        source_mode: str = "combined",
    ) -> dict:
        """
        Tác vụ 1: Quét cụm trang PDF (kết hợp Ảnh trang PDF + Text Layer) theo chuẩn vact-exam-package
        để bóc câu hỏi, công thức LaTeX, đáp án đúng, lời giải VÀ tách riêng tọa độ hình câu hỏi / hình lời giải.
        """
        keys = cls.get_keys(db)
        mode_instruction = {
            "question": (
                "VAI TRÒ FILE HIỆN TẠI: ĐÂY LÀ FILE ĐỀ THI GỐC (Question PDF).\n"
                "- Nguồn chuẩn cho `passage`, `stem`, `options`, và hình vẽ câu hỏi (`figure_box`).\n"
                "- KHÔNG tự suy đoán hay bịa `correct_answer` hoặc `explanation` nếu trang đề không in đáp án/lời giải (hãy để chuỗi rỗng `\"\"`).\n"
                "- Không cắt nhầm bảng đáp án/lời giải nếu có; chỉ cắt hình vẽ thuộc đề bài vào `figure_box`."
            ),
            "solution": (
                "VAI TRÒ FILE HIỆN TẠI: ĐÂY LÀ FILE ĐÁP ÁN / LỜI GIẢI (Solution PDF).\n"
                "- Nguồn chuẩn cho `correct_answer`, `explanation`, và hình vẽ minh họa lời giải (`explanation_figure_box`).\n"
                "- TUYỆT ĐỐI KHÔNG gắn hình vẽ chỉ có trong file lời giải vào `figure_box` (luôn đặt `has_figure: false`, `figure_box: null` ở chế độ này).\n"
                "- Mọi hình vẽ hình học, đồ thị, bảng biến thiên, sơ đồ trong phần lời giải phải đặt vào `has_explanation_figure: true` và `explanation_figure_box`.\n"
                "- Nếu trang lời giải chỉ có số câu + đáp án + lời giải (không in lại đề/4 phương án), cứ để `stem`/`options` rỗng nếu không có; hệ thống sẽ tự ghép với file Đề thi."
            ),
        }.get(
            source_mode,
            (
                "VAI TRÒ FILE HIỆN TẠI: FILE GỘP ĐỀ + LỜI GIẢI (Combined PDF).\n"
                "- Tách rạch ròi hình vẽ thuộc đề bài (`figure_box`) và hình vẽ/đồ thị chỉ xuất hiện trong phần `Lời giải` (`explanation_figure_box`).\n"
                "- Tuyệt đối không đưa hình minh họa của phần lời giải vào `figure_box` của câu hỏi."
            ),
        )

        prompt = f"""Bạn là hệ thống số hóa đề thi Đánh giá năng lực ĐHQG TP.HCM (V-ACT) theo chuẩn vact-exam-package.
Tôi gửi cho bạn {len(page_images_b64)} hình ảnh của các trang PDF (tương ứng trang {page_numbers}) cùng với văn bản thô trích xuất được.
Lưu ý: Trên trang có thể có watermark 'LUYỆN THI ĐÁNH GIÁ NĂNG LỰC - TEAM EMPIRE' đè lên chữ. Hãy đối chiếu ảnh với văn bản thô; không tự suy đoán ký tự, đáp án hoặc dữ kiện bị che khuất.

{mode_instruction}

NHIỆM VỤ:
Hãy trích xuất TẤT CẢ các câu hỏi trắc nghiệm xuất hiện trong các trang này và trả về DUY NHẤT một chuỗi JSON hợp lệ theo cấu trúc sau (không bọc ngoài bằng lời chào):

QUAN TRỌNG VỀ CÂU HỎI VẮT QUA HAI TRANG:
- Các batch được gửi theo cửa sổ 2 trang CHỒNG LẤN một trang (ví dụ: 1–2, 2–3, 3–4), vì vậy một trang có thể xuất hiện ở hai batch liên tiếp.
- Hãy đọc hai trang như một vùng nội dung liên tục. Nếu câu hỏi bắt đầu ở trang đầu và phần thân, dữ kiện, bảng hoặc phương án tiếp tục ở trang sau, phải ghép chúng thành MỘT câu hỏi hoàn chỉnh.
- Không coi phần chữ ở đầu trang sau là một câu hỏi mới nếu đó là phần tiếp nối rõ ràng của câu trước.
- Nếu một câu chỉ xuất hiện một phần trong batch nhưng phần còn lại có thể ở trang liền kề ngoài batch, chỉ trích xuất những phần chắc chắn; không tự điền nội dung thiếu.
- Nếu một câu hỏi xuất hiện lại trong trang chồng lấn, vẫn trả về cùng số câu và nội dung tốt nhất có thể đọc được; hệ thống sẽ hợp nhất bản trùng theo mức độ đầy đủ.

{{
  "questions": [
    {{
      "number": 68,
      "section": "Tiếng Việt | Tiếng Anh | Toán học | Tư duy khoa học",
      "passage": "Đoạn văn / thông tin chung nếu câu hỏi này thuộc chùm câu hỏi 'Dựa vào thông tin dưới đây...'. Giữ nguyên phân đoạn bằng \\n\\n giữa các đoạn văn và \\n giữa các dòng thơ/hội thoại/bảng; KHÔNG gộp thành 1 dòng dài. Giữ chữ IN ĐẬM bằng **chữ đậm** và chữ GẠCH CHÂN bằng <u>chữ gạch chân</u>. Nếu có bảng số liệu, biểu diễn bằng Markdown Table chuẩn. Nếu câu đơn lẻ thì để ''",
      "stem": "Nội dung câu hỏi nguyên văn (bỏ '[EMPIRE TEAM]' và 'Câu X:' ở đầu câu, không để sót dấu ** lẻ). Giữ nguyên **in đậm** và <u>gạch chân</u>. MỌI công thức toán/lý/hóa viết bằng LaTeX trong $...$ hoặc $$...$$.",
      "options": {{
        "A": "Nội dung đáp án A (KHÔNG dính 'Lời giải:', 'Đáp án:', hay đoạn dẫn câu sau)",
        "B": "Nội dung đáp án B",
        "C": "Nội dung đáp án C",
        "D": "Nội dung đáp án D"
      }},
      "correct_answer": "A hoặc B hoặc C hoặc D (hoặc '' nếu file đề không có đáp án; nếu đề lỗi không có đáp án đúng thì đặt 'A' và thêm '**(Đề sai: không có đáp án đúng, mặc định chọn A)**' vào cuối stem)",
      "explanation": "Toàn bộ lời giải chi tiết (nếu có trong trang, không dính đoạn dẫn câu tiếp theo). Công thức viết dạng LaTeX $...$.",
      "has_figure": false,
      "figure_page_index": 0,
      "figure_box": null,
      "has_explanation_figure": false,
      "explanation_figure_page_index": 0,
      "explanation_figure_box": null
    }}
  ]
}}

QUY TẮC ĐỊNH DẠNG IN ĐẬM, GẠCH CHÂN & LATEX HYGIENE:
- **In đậm**: bọc bằng `**từ đó**` (ví dụ từ quy chiếu `**There**`, `**it**`, từ nhấn mạnh `**không**`).
- **Gạch chân**: bọc bằng `<u>cụm từ</u>` (đặc biệt câu Tiếng Anh tìm lỗi sai; TUYỆT ĐỐI KHÔNG dùng `__cụm từ__`). Trong câu tìm lỗi sai Tiếng Anh, giữ `<u>...</u>` trong `stem`, còn `options` A–D chỉ ghi cụm từ tương ứng (không tự thêm tiền tố `A.`, `B.`).
- **Toán học (Câu 61–90) LaTeX Hygiene (BẮT BUỘC)**:
  + Dựng lại toàn bộ công thức từ ẢNH trang PDF, không copy ký tự lỗi font OCR.
  + KHÔNG ĐƯỢC để từ khóa toán học (`sin`, `cos`, `tan`, `cot`, `log`, `ln`, `lim`, `sqrt`, `frac`) trần ngoài dấu `$...$`, kể cả trong cụm tiếng Việt (ví dụ: viết `định lý $\\sin$` thay vì `định lý sin`).
  + KHÔNG ĐƯỢC để toán tử trần (`=`, `×`, `÷`, `≤`, `≥`, `⇒`, `⇔`) ngoài dấu `$...$` trong `stem`, `options`, `explanation` của phần Toán học (ví dụ: viết `Tổng số cách là: $3 \\times 4 = 12$` thay vì `Tổng số cách = 3 × 4 = 12`).

QUY TẮC PHÂN LOẠI PHẦN THI (section):
- Đề chuẩn 120 câu: Câu 1–30 "Tiếng Việt", 31–60 "Tiếng Anh", 61–90 "Toán học", 91–120 "Tư duy khoa học".
- Đề luyện riêng từng phần/chuyên đề: giữ đúng số câu gốc trong đề và gán đúng tên phần theo nội dung thực tế của câu hỏi (một trong 4 giá trị: "Tiếng Việt", "Tiếng Anh", "Toán học", "Tư duy khoa học").

QUY TẮC TỰ ĐỘNG CẮT HÌNH VẼ (tọa độ [ymin, xmin, ymax, xmax] thang 0–1000, lấy dư lề ~15 đơn vị):
- `figure_box`: CHỈ dùng cho hình vẽ thuộc ĐỀ BÀI (hình học, đồ thị, biểu đồ, ống đong, sơ đồ thí nghiệm...; bỏ qua logo EMPIRE TEAM).
- `explanation_figure_box`: CHỈ dùng cho hình vẽ, đồ thị, bảng biến thiên, hình dựng phụ xuất hiện trong LỜI GIẢI.
- Nếu câu hỏi chỉ có công thức hoặc bảng số liệu chữ (đã chuyển sang Markdown Table), đặt `has_figure: false`, `figure_box: null`.

VĂN BẢN THÔ HỖ TRỢ ĐỐI CHIẾU:
{raw_text[:18000]}
"""

        # Never route a vision/OCR task to a text-only provider. Skip unconfigured
        # providers explicitly so diagnostics show the real reason for fallback.
        # If all providers in a round fail transiently, retry the complete queue
        # until the configured total budget expires.
        queue = []
        errors = []
        if keys["gemini"]:
            queue.extend([
                (f"Gemini Vision • {GEMINI_VISION_MODEL}", lambda: cls.call_gemini(
                    keys["gemini"], GEMINI_VISION_MODEL, prompt,
                    images_b64=page_images_b64, json_mode=True,
                    request_timeout_seconds=VISION_HTTP_TIMEOUT_SECONDS
                )),
                (f"Gemini Vision • {GEMINI_VISION_FALLBACK_MODEL}", lambda: cls.call_gemini(
                    keys["gemini"], GEMINI_VISION_FALLBACK_MODEL, prompt,
                    images_b64=page_images_b64, json_mode=True,
                    request_timeout_seconds=VISION_HTTP_TIMEOUT_SECONDS
                )),
            ])
        else:
            errors.append("Gemini Vision: bỏ qua vì chưa cấu hình GEMINI_API_KEY.")

        if keys["openrouter"]:
            queue.append((f"OpenRouter Vision • {OPENROUTER_VISION_MODEL}", lambda: cls.call_openai_compatible(
                "https://openrouter.ai/api/v1", keys["openrouter"], OPENROUTER_VISION_MODEL,
                prompt, images_b64=page_images_b64, json_mode=True,
                max_tokens=VISION_MAX_OUTPUT_TOKENS,
                request_timeout_seconds=VISION_HTTP_TIMEOUT_SECONDS
            )))
        else:
            errors.append("OpenRouter Vision: bỏ qua vì chưa cấu hình OPENROUTER_API_KEY.")

        if keys["xkiro"]:
            queue.append((f"xKiro Vision • {keys['xkiro_model']}", lambda: cls.call_openai_compatible(
                keys["xkiro_base_url"], keys["xkiro"], keys["xkiro_model"],
                prompt, images_b64=page_images_b64, json_mode=True,
                max_tokens=VISION_MAX_OUTPUT_TOKENS,
                request_timeout_seconds=VISION_HTTP_TIMEOUT_SECONDS
            )))
        else:
            errors.append("xKiro Vision: bỏ qua vì chưa cấu hình XKIRO_API_KEY.")

        if not queue:
            raise HTTPException(
                status_code=503,
                detail="Chưa cấu hình API key cho bất kỳ nhà cung cấp Vision nào. Hãy cấu hình Gemini, OpenRouter hoặc xKiro; hoặc dùng chức năng nhập ZIP không cần AI."
            )

        deadline = time.monotonic() + VISION_TOTAL_BUDGET_SECONDS
        started_at = time.monotonic()
        try:
            await asyncio.wait_for(
                AI_VISION_SEMAPHORE.acquire(),
                timeout=min(AI_VISION_QUEUE_WAIT_SECONDS, max(0.1, deadline - time.monotonic()))
            )
        except asyncio.TimeoutError:
            raise HTTPException(
                status_code=503,
                detail=f"Hàng chờ quét PDF đang bận. Hãy thử lại sau tối đa {AI_VISION_QUEUE_WAIT_SECONDS} giây."
            )

        try:
            active_queue = list(queue)
            round_number = 0
            while active_queue and time.monotonic() < deadline:
                round_number += 1
                for provider_label, fn in list(active_queue):
                    remaining = deadline - time.monotonic()
                    if remaining <= 0:
                        break
                    try:
                        raw_out = await asyncio.wait_for(
                            fn(), timeout=min(float(VISION_PROVIDER_TIMEOUT_SECONDS), remaining)
                        )
                        cleaned = raw_out.strip()
                        if cleaned.startswith("```"):
                            cleaned = cleaned.split("\n", 1)[-1]
                            if cleaned.endswith("```"):
                                cleaned = cleaned.rsplit("```", 1)[0]
                        if not cleaned.startswith("{"):
                            first_brace = cleaned.find("{")
                            last_brace = cleaned.rfind("}")
                            if first_brace >= 0 and last_brace > first_brace:
                                cleaned = cleaned[first_brace:last_brace + 1]
                        parsed = json.loads(cleaned.strip())
                        if isinstance(parsed, list):
                            parsed = {"questions": parsed}
                        questions = parsed.get("questions", []) if isinstance(parsed, dict) else []
                        if not isinstance(questions, list):
                            raise ValueError("JSON trả về không chứa mảng questions hợp lệ.")
                        if not questions:
                            raise ValueError("AI trả về mảng questions rỗng; sẽ thử lại hàng chờ Vision.")
                        if any(not isinstance(question, dict) for question in questions):
                            raise ValueError("Mảng questions có phần tử không phải object; sẽ thử lại hàng chờ Vision.")
                        normalized_questions = normalize_and_audit_pdf_questions(
                            questions, source_mode=source_mode
                        )
                        return {
                            "questions": normalized_questions,
                            "provider": provider_label,
                            "source_mode": source_mode,
                            "round": round_number,
                            "elapsed_seconds": round(time.monotonic() - started_at, 1)
                        }
                    except Exception as e:
                        if isinstance(e, (asyncio.TimeoutError, httpx.TimeoutException)):
                            reason = f"hết thời gian chờ phản hồi sau tối đa {VISION_PROVIDER_TIMEOUT_SECONDS} giây (timeout)"
                        elif isinstance(e, httpx.RequestError):
                            reason = f"lỗi kết nối {type(e).__name__}: {str(e) or 'không có chi tiết'}"
                        else:
                            reason = str(e).strip() or f"{type(e).__name__} (không có thông báo chi tiết)"
                        errors.append(f"Lượt {round_number} • {provider_label}: {reason}")

                        # Do not waste the remaining budget on permanent credentials,
                        # credit, invalid-model, or malformed-request errors. Transient
                        # timeouts, 429, 5xx and malformed model output remain retryable.
                        status_match = re.search(r"HTTP\s+(400|401|402|403|404|405|413|422)\b", reason)
                        if status_match:
                            active_queue = [item for item in active_queue if item[0] != provider_label]
                if active_queue and time.monotonic() < deadline:
                    await asyncio.sleep(min(1.0, max(0.0, deadline - time.monotonic())))
        finally:
            AI_VISION_SEMAPHORE.release()

        elapsed = round(time.monotonic() - started_at, 1)
        budget_text = f"hết ngân sách thời gian Vision ({VISION_TOTAL_BUDGET_SECONDS} giây; đã chạy {round_number} lượt; {elapsed} giây)."
        if not active_queue:
            budget_text = "Các provider còn lại đều trả lỗi cấu hình/credit/model không thể khắc phục bằng retry."
        # Bound the diagnostic payload so a long retry cycle cannot create an
        # enormous HTTP response for the browser or an external caller.
        diagnostic_lines = errors[-24:]
        prefix = ["Đã thử lại tuần tự hết các model còn khả dụng." if round_number > 1 else "Đã thử một lượt hàng chờ Vision."]
        raise HTTPException(
            status_code=503,
            detail="Không thể phân tích cụm trang PDF. " + budget_text + " " + " ".join(prefix) + " Chi tiết gần nhất: " + " | ".join(diagnostic_lines)
        )


