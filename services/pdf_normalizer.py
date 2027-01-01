"""Post-processing and quality-gate auditing for AI-extracted V-ACT PDF chunks.

Mirrors the structural and formatting rules of the ``vact-exam-package`` plugin
so extracted questions are clean, KaTeX-safe, and flagged with ``quality_issues``
before saving.
"""
from __future__ import annotations

import re
from typing import Any, Dict, List, Tuple

from services.latex_guard import sanitize_latex, validate_latex

MAX_QUESTIONS_PER_EXAM = 300

VALID_SECTIONS: Tuple[str, ...] = (
    "Tiếng Việt",
    "Tiếng Anh",
    "Toán học",
    "Tư duy khoa học",
)

SECTION_ALIASES: Dict[str, str] = {name.casefold(): name for name in VALID_SECTIONS}

SECTION_BY_RANGE: Tuple[Tuple[int, int, str], ...] = (
    (1, 30, "Tiếng Việt"),
    (31, 60, "Tiếng Anh"),
    (61, 90, "Toán học"),
    (91, 120, "Tư duy khoa học"),
)

_MATH_SEG_RE = re.compile(
    r"(\$\$[\s\S]*?\$\$|\$[^$\n]+?\$|\\\[[\s\S]*?\\\]|\\\([\s\S]*?\\\))"
)
_PUA_RE = re.compile(r"[\ue000-\uf8ff]")
_OPTION_SPILL_RE = re.compile(
    r"(?i)(?:lời\s*giải\s*(?:gốc)?\s*[:.]|^\s*lời\s*giải\b|đáp\s*án\s*(?:đúng)?\s*:|dựa\s*vào\s*thông\s*tin\s*dưới\s*đây)"
)
_EXPLANATION_SPILL_RE = re.compile(
    r"(?i)dựa\s*vào\s*thông\s*tin\s*dưới\s*đây\s*để\s*trả\s*lời"
)
_TOAN_BARE_KW_RE = re.compile(
    r"\b(?:sin|cos|cot|log|ln|lim|sqrt|frac)\b"
    r"|\btan(?=\s*(?:\(|[_^0-9]|[A-Za-z]\b|(?:alpha|beta|gamma|theta|phi|pi)\b))"
)
_TOAN_BARE_OP_RE = re.compile(r"[=×÷≤≥⇒⇔∫∑√]")
_TOAN_RAW_MATH_RE = re.compile(
    r"(?:\b(?:log|sin|cos|cot|lim|sqrt)(?![A-Za-z])\s*\d*\s*[A-Za-z(]"
    r"|\btan(?=\s*(?:\(|[_^0-9]|[A-Za-z]\b|(?:alpha|beta|gamma|theta|phi|pi)\b))"
    r"|\b[A-Za-z]\s*[_^]"
    r"|[=≤≥∫∑√]"
    r"|(?<![/\d])\d+\s*/\s*\d+(?![/\d]))"
)
_EMPIRE_PREFIX_RE = re.compile(
    r"^\s*(?:\*{1,2}\s*)?\[\s*EMPIRE\s*TEAM\s*\](?:\s*\*{1,2})?\s*[:.\-]?\s*",
    re.IGNORECASE,
)
_CAU_PREFIX_RE = re.compile(
    r"^\s*(?:\*{1,2}\s*)?Câu\s+\d+\s*[:.]\s*(?:\*{1,2}\s*)?",
    re.IGNORECASE,
)
_UNDERLINE_DUNDER_RE = re.compile(r"__([^_\n]+?)__")
# A pure-number option like "1." parses as an empty Markdown ordered list in
# the frontend and vanishes; drop the trailing sentence dot at import time.
_PURE_NUMBER_OPTION_RE = re.compile(r"^(-?\d+(?:[.,]\d+)?)\.$")


def normalize_section_name(raw: Any) -> str:
    """Return canonical V-ACT section name when recognized, else trimmed string."""
    text = str(raw or "").strip()
    return SECTION_ALIASES.get(text.casefold(), text)


def section_for_number(number: int) -> str:
    """Return the default V-ACT 120-question section name for question 1..120, or ''."""
    for lo, hi, name in SECTION_BY_RANGE:
        if lo <= number <= hi:
            return name
    return ""


def _decode_safe_entities(text: str) -> str:
    if not text:
        return text
    return (
        text.replace("&#92;", "\\")
        .replace("&bsol;", "\\")
        .replace("&#x20;", " ")
        .replace("&nbsp;", " ")
    )


def _replace_outside_math(text: str, transform) -> str:
    parts = _MATH_SEG_RE.split(text)
    for idx in range(0, len(parts), 2):
        parts[idx] = transform(parts[idx])
    return "".join(parts)


def _strip_leading_question_markers(stem: str) -> str:
    cleaned = _EMPIRE_PREFIX_RE.sub("", stem or "")
    cleaned = _CAU_PREFIX_RE.sub("", cleaned)
    # Remove any stray leading '**' left behind after stripping bolded prefix
    stripped = cleaned.lstrip()
    if stripped.startswith("**") and stripped.count("**") % 2 == 1:
        cleaned = stripped[2:].lstrip()
    return cleaned


def clean_field_text(text: Any, *, is_stem: bool = False) -> str:
    """Normalize entities, underline syntax, prefixes, and KaTeX delimiters."""
    if text is None:
        return ""
    value = str(text)
    value = _decode_safe_entities(value)
    if is_stem:
        value = _strip_leading_question_markers(value)
    # Convert __underline__ outside math blocks into <u>underline</u>
    value = _replace_outside_math(
        value,
        lambda seg: _UNDERLINE_DUNDER_RE.sub(r"<u>\1</u>", seg),
    )
    value = sanitize_latex(value)
    return value.strip() if is_stem else value


def strip_pure_number_option_dot(text: Any) -> str:
    """Drop the trailing sentence dot from a pure-number option ("1." -> "1")."""
    value = str(text or "").strip()
    m = _PURE_NUMBER_OPTION_RE.match(value)
    return m.group(1) if m else value


def _check_underline_and_bold(text: str, field: str, issues: List[str]) -> None:
    depth = 0
    for tag in re.finditer(r"<(/?)u>", text, flags=re.IGNORECASE):
        if tag.group(1) == "":
            depth += 1
            if depth > 1:
                issues.append(f"{field}: thẻ <u> bị lồng nhau")
                break
        else:
            depth -= 1
            if depth < 0:
                issues.append(f"{field}: thừa thẻ đóng </u>")
                break
    if depth > 0:
        issues.append(f"{field}: thiếu thẻ đóng </u>")

    outside = _MATH_SEG_RE.sub("", text)
    if "__" in outside:
        issues.append(f"{field}: còn dấu '__' ngoài công thức (nên dùng <u>...</u>)")
    if outside.count("**") % 2 == 1:
        issues.append(f"{field}: dấu '**' in đậm không cân bằng")


def audit_question_quality(
    question: Dict[str, Any],
    source_mode: str = "combined",
) -> List[str]:
    """Return human-readable quality issues for a single normalized question."""
    issues: List[str] = []
    try:
        num = int(question.get("number", 0))
    except (TypeError, ValueError):
        num = 0

    if not 1 <= num <= MAX_QUESTIONS_PER_EXAM:
        issues.append(f"Số câu phải nằm trong khoảng 1–{MAX_QUESTIONS_PER_EXAM}")

    section = normalize_section_name(question.get("section"))
    if section not in SECTION_ALIASES.values():
        issues.append("Phân môn phải là một trong 4 phần: Tiếng Việt, Tiếng Anh, Toán học, Tư duy khoa học")

    stem = str(question.get("stem") or "")
    passage = str(question.get("passage") or "")
    explanation = str(question.get("explanation") or "")
    options = question.get("options") if isinstance(question.get("options"), dict) else {}

    if source_mode != "solution":
        if not stem.strip():
            issues.append("Thiếu nội dung câu hỏi (stem)")
        missing_opts = [k for k in ("A", "B", "C", "D") if not str(options.get(k) or "").strip()]
        if missing_opts:
            issues.append(f"Thiếu phương án {', '.join(missing_opts)}")

    if source_mode != "question":
        ans = str(question.get("correct_answer") or "").strip().upper()
        if ans not in {"A", "B", "C", "D"}:
            issues.append("Chưa có đáp án đúng (A/B/C/D)")

    fields: Dict[str, str] = {
        "stem": stem,
        "passage": passage,
        "explanation": explanation,
    }
    for k in ("A", "B", "C", "D"):
        fields[f"option_{k}"] = str(options.get(k) or "")

    for field_name, value in fields.items():
        if not value:
            continue
        if _PUA_RE.search(value):
            issues.append(f"{field_name}: chứa ký tự lỗi font OCR (Private Use Area)")
        if field_name.startswith("option_") and _OPTION_SPILL_RE.search(value):
            issues.append(f"{field_name}: có dấu hiệu dính lời giải hoặc đoạn dẫn")
        if field_name == "explanation" and _EXPLANATION_SPILL_RE.search(value):
            issues.append("explanation: có dấu hiệu dính đoạn dẫn câu tiếp theo")

        _check_underline_and_bold(value, field_name, issues)

        latex_errs = validate_latex(value)
        for err in latex_errs:
            issues.append(f"{field_name}: {err}")

        if section == "Toán học":
            outside = _MATH_SEG_RE.sub("", value)
            kw = _TOAN_BARE_KW_RE.search(outside)
            if kw:
                issues.append(
                    f"{field_name}: từ khóa Toán '{kw.group(0)}' nằm ngoài dấu $...$"
                )
            elif _TOAN_BARE_OP_RE.search(outside) or _TOAN_RAW_MATH_RE.search(outside):
                issues.append(
                    f"{field_name}: biểu thức/ký hiệu Toán nằm ngoài dấu $...$"
                )

    return issues


def normalize_and_audit_pdf_questions(
    questions: List[Dict[str, Any]],
    source_mode: str = "combined",
) -> List[Dict[str, Any]]:
    """Normalize extracted PDF questions and attach ``quality_issues`` + ``needs_review``."""
    normalized: List[Dict[str, Any]] = []
    for raw in questions:
        if not isinstance(raw, dict):
            continue
        item = dict(raw)
        try:
            num = int(item.get("number") or 0)
        except (TypeError, ValueError):
            num = 0
        raw_section = normalize_section_name(item.get("section"))
        item["number"] = num
        item["section"] = raw_section if raw_section in SECTION_ALIASES.values() else (section_for_number(num) or raw_section)

        item["passage"] = clean_field_text(item.get("passage") or "")
        item["stem"] = clean_field_text(item.get("stem") or "", is_stem=True)
        item["explanation"] = clean_field_text(item.get("explanation") or "")

        raw_opts = item.get("options") if isinstance(item.get("options"), dict) else {}
        item["options"] = {}
        for k in ("A", "B", "C", "D"):
            item["options"][k] = strip_pure_number_option_dot(clean_field_text(raw_opts.get(k) or ""))

        ans = str(item.get("correct_answer") or "").strip().upper()
        item["correct_answer"] = ans if ans in {"A", "B", "C", "D"} else ""

        issues = audit_question_quality(item, source_mode=source_mode)
        item["quality_issues"] = issues
        item["needs_review"] = bool(issues)
        normalized.append(item)

    return normalized
