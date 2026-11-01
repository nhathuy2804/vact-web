# V-ACT V7 – Math rendering reliability update

This patch is intended for an existing V-ACT V6 deployment. It does not change the database schema or exam JSON format.

## What changed
- Adds a locally hosted MathJax CHTML fallback and its font assets under `static/mathjax/`.
- Keeps KaTeX as the preferred renderer when its CDN has loaded successfully.
- Falls back to the local MathJax renderer when KaTeX is unavailable or blocked.
- Adds a safe Markdown fallback when Marked or DOMPurify cannot load, so `**bold**` and `&#x20;` do not remain raw.
- Normalizes common whitespace and dollar-sign HTML entities before parsing.
- Prevents the mutation observer from repeatedly re-typesetting MathJax/KaTeX output nodes.
- Supports `$...$`, `$$...$$`, `\\(...\\)`, and `\\[...\\]` consistently.

## Q108 data
The corrected Q108 stem in the provided exam package already contains the expected LaTeX delimiters:
`Một màng cảm biến có diện tích \\(S=2{,}0\\,\\mathrm{cm}^2\\) chịu tác dụng của lực \\(F=10\\,\\mathrm{N}\\)...`

This update addresses the display/rendering path. If the existing database row was imported from an older package that contained flattened OCR without math delimiters, re-import the corrected exam package after backing up/keeping the old exam until verified.

## Deployment
Overwrite the existing repository with this V7 bundle, keeping `.git/`, `.env`, and `.venv/`, then `git add .`, `git commit`, `git push origin main`. Render should deploy the latest commit. No new environment variables or database migration are required.
