import re
from typing import List, Tuple

_MATH_BLOCK_RE = re.compile(
    r"(\$\$[\s\S]+?\$\$|\\\[[\s\S]+?\\\]|\\\([\s\S]+?\\\)|(?<!\\)\$(?!\$)[^\n$]+?(?<!\\)\$)"
)

_UNSUPPORTED_ENV_RE = re.compile(r"\\(begin|end)\{(align\*?|eqnarray\*?)\}")
_CODE_FENCE_MATH_RE = re.compile(
    r"`(\$\$[\s\S]+?\$\$|\\\[[\s\S]+?\\\]|\\\([\s\S]+?\\\)|(?<!\\)\$(?!\$)[^\n`]+?(?<!\\)\$)`"
)
_DISPLAY_ONLY_ENV_RE = re.compile(r"\\begin\{(?:aligned|cases|array|matrix|pmatrix|bmatrix|vmatrix|gather\*?)\}")


def _count_braces(tex: str) -> int:
    """Return net unclosed '{' count, ignoring escaped braces."""
    balance = 0
    i = 0
    n = len(tex)
    while i < n:
        ch = tex[i]
        if ch == "\\" and i + 1 < n:
            i += 2
            continue
        if ch == "{":
            balance += 1
        elif ch == "}":
            balance -= 1
        i += 1
    return balance


def _count_left_right(tex: str) -> Tuple[int, int]:
    lefts = len(re.findall(r"\\left(?![A-Za-z])", tex))
    rights = len(re.findall(r"\\right(?![A-Za-z])", tex))
    return lefts, rights


def _fix_tex_body(tex: str) -> str:
    """Repair common syntax issues inside a single TeX expression."""
    fixed = _UNSUPPORTED_ENV_RE.sub(lambda m: f"\\{m.group(1)}{{aligned}}", tex)
    fixed = re.sub(r"\\mathscr\b", r"\\mathcal", fixed)

    # Fix unclosed braces at the end, or trim trailing excess '}'
    balance = _count_braces(fixed)
    if balance > 0:
        fixed = fixed + ("}" * balance)
    elif balance < 0:
        excess = -balance
        while excess > 0 and fixed.rstrip().endswith("}"):
            fixed = fixed.rstrip()[:-1]
            excess -= 1

    # Balance \left without \right
    lefts, rights = _count_left_right(fixed)
    if lefts > rights:
        fixed = fixed + (" \\right." * (lefts - rights))

    return fixed


def sanitize_latex(text: str) -> str:
    """Normalize and auto-repair common LLM LaTeX issues for KaTeX rendering."""
    if not text:
        return text

    # 1. Unwrap inline code backticks around LaTeX expressions
    cleaned = _CODE_FENCE_MATH_RE.sub(r"\1", text)

    # 2. Replace unsupported environments/macros globally first
    cleaned = _UNSUPPORTED_ENV_RE.sub(lambda m: f"\\{m.group(1)}{{aligned}}", cleaned)
    cleaned = re.sub(r"\\mathscr\b", r"\\mathcal", cleaned)

    # 3. Repair each math block and promote multiline/display-env inline math to $$...$$
    def _replace_block(match: re.Match) -> str:
        raw = match.group(0)
        if raw.startswith("$$") and raw.endswith("$$"):
            body = _fix_tex_body(raw[2:-2])
            return f"$${body}$$"
        if raw.startswith("\\[") and raw.endswith("\\]"):
            body = _fix_tex_body(raw[2:-2])
            return f"\\[{body}\\]"
        if raw.startswith("\\(") and raw.endswith("\\)"):
            body = _fix_tex_body(raw[2:-2])
            if "\n" in body or _DISPLAY_ONLY_ENV_RE.search(body):
                return f"$${body}$$"
            return f"\\({body}\\)"
        # Single $...$
        body = _fix_tex_body(raw[1:-1])
        if "\n" in body or _DISPLAY_ONLY_ENV_RE.search(body):
            return f"$${body}$$"
        return f"${body}$"

    cleaned = _MATH_BLOCK_RE.sub(_replace_block, cleaned)
    return cleaned


def _check_env_balance(tex: str) -> List[str]:
    errs: List[str] = []
    stack: List[str] = []
    for kind, env in re.findall(r"\\(begin|end)\{([^}]+)\}", tex):
        if kind == "begin":
            stack.append(env)
        else:
            if not stack:
                errs.append(f"\\end{{{env}}} không có \\begin tương ứng")
            elif stack[-1] != env:
                errs.append(f"Môi trường \\begin{{{stack[-1]}}} đóng bằng \\end{{{env}}}")
                stack.pop()
            else:
                stack.pop()
    for unclosed in stack:
        errs.append(f"Thiếu \\end{{{unclosed}}}")
    return errs


def _check_frac_args(tex: str) -> List[str]:
    """Verify each \\frac / \\dfrac / \\tfrac has two {...} groups (simple brace check)."""
    errs: List[str] = []
    for m in re.finditer(r"\\(?:d|t)?frac(?![A-Za-z])", tex):
        idx = m.end()
        groups = 0
        n = len(tex)
        for _ in range(2):
            while idx < n and tex[idx].isspace():
                idx += 1
            if idx >= n:
                break
            if tex[idx] == "{":
                depth = 1
                idx += 1
                while idx < n and depth > 0:
                    if tex[idx] == "\\" and idx + 1 < n:
                        idx += 2
                        continue
                    if tex[idx] == "{":
                        depth += 1
                    elif tex[idx] == "}":
                        depth -= 1
                    idx += 1
                if depth == 0:
                    groups += 1
            else:
                # Single-token shorthand like \frac12
                idx += 1
                groups += 1
        if groups < 2:
            errs.append(f"Lệnh {m.group(0)} thiếu đối số")
    return errs


def validate_latex(text: str) -> List[str]:
    """Return a list of KaTeX/LaTeX syntax issues found in text (empty if valid)."""
    if not text:
        return []

    errors: List[str] = []
    blocks = _MATH_BLOCK_RE.findall(text)

    for block in blocks:
        if block.startswith(("$$", "\\[", "\\(")):
            body = block[2:-2]
        else:
            body = block[1:-1]

        if _count_braces(body) != 0:
            errors.append(f"Ngoặc nhọn {{}} chưa cân bằng trong: {block[:60]}")

        lefts, rights = _count_left_right(body)
        if lefts != rights:
            errors.append(f"Số lượng \\left ({lefts}) và \\right ({rights}) không khớp trong: {block[:60]}")

        errors.extend(_check_env_balance(body))
        errors.extend(_check_frac_args(body))

        if _UNSUPPORTED_ENV_RE.search(body):
            errors.append(f"Dùng môi trường không tương thích KaTeX trong: {block[:60]}")

    # Check for unclosed delimiters outside matched math blocks
    outside = _MATH_BLOCK_RE.sub(" ", text)
    if "$$" in outside:
        errors.append("Cặp delimiter $$ chưa đóng")
    if "\\[" in outside or "\\]" in outside:
        errors.append("Cặp delimiter \\[ \\] chưa đóng")
    if "\\(" in outside or "\\)" in outside:
        errors.append("Cặp delimiter \\( \\) chưa đóng")
    # Count remaining unescaped single $
    single_dollars = len(re.findall(r"(?<!\\)\$", outside))
    if single_dollars % 2 != 0:
        errors.append("Dấu $ đơn bị lẻ (chưa đóng công thức)")

    return errors
