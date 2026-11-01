# V-ACT V8 – Math rendering pipeline fix

## Why this update exists

The exam-package ZIP attached by the user stores the shared passage for questions 103–105 with valid TeX delimiters, for example:

- `\\(\\mathrm{F}^-\\)`
- `\\(0{,}2\\,\\mathrm{gam}\\)`
- `\\(70\\,\\mathrm{kg}\\)`

The issue therefore occurs in the frontend rendering pipeline, not in the attached ZIP data.

## What changed

- TeX spans are extracted into inert placeholders **before** Markdown parsing.
- After Markdown sanitization, placeholders are restored as fixed, locally generated spans with escaped `data-vact-tex` attributes.
- The renderer invokes KaTeX `renderToString()` directly on those spans; it no longer relies on scanning delimiters in final Markdown HTML.
- When the public KaTeX CDN is unavailable, the locally bundled MathJax uses `tex2chtmlPromise()` on the exact TeX payload.
- Entity normalization supports HTML-encoded backslashes, dollar delimiters and non-breaking spaces.
- A narrow repair covers legacy parenthesized expressions that contain clear TeX commands but have lost only the `\\(...\\)` wrapper.
- The MutationObserver ignores generated math output to avoid render loops.

## Deploy

This is a frontend-only update. No database migration and no environment variable changes are required.

1. Extract the ZIP.
2. Copy the contents of `vact-web/` over the existing local repository, preserving `.git/`, `.env`, and `.venv/`.
3. Run `git add .`.
4. Run `git commit -m "Fix math rendering with TeX source spans"`.
5. Run `git push origin main`.
6. Let Render auto-deploy or choose Manual Deploy → Deploy latest commit.
7. Hard-refresh the browser with Ctrl+F5.

## Regression test

After deployment, open the exam package and check the shared passage for questions 103–105. The fluoride ion, gram, kilogram and mg/L expressions must render as mathematical notation rather than showing raw `\\mathrm{...}` text. Also check an inline expression in chat and a display equation in an explanation.

## Scope and limitation

This frontend update fixes rendering when the stored content contains valid TeX or recognizable legacy TeX. It cannot reconstruct a mathematically corrupted source where OCR has already lost the intended exponent, fraction, symbol or value; that must be corrected in the exam package itself.
