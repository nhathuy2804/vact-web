# V-ACT V7 – Math rendering and CDN resilience

## Why this update exists
Some previously imported question content includes valid LaTeX delimiters but appeared as raw text such as `**...**`, `\mathrm{cm}^2`, or `&#x20;` when one or more CDN scripts did not load or when the source had HTML-encoded delimiters.

## Permanent frontend improvements
- Bundles MathJax locally under `static/mathjax/` as an offline/CDN-independent math renderer.
- Keeps KaTeX as the preferred renderer when its public CDN successfully loads.
- Falls back to the local MathJax renderer if KaTeX is unavailable.
- Keeps a safe Markdown fallback for bold/italic/inline-code when Marked or DOMPurify cannot load.
- Normalizes common HTML entities for backslash, dollar sign, and spaces before parsing.
- Repairs only a narrow legacy case where a parenthesized formula contains recognizable TeX commands such as `\mathrm`, `\frac`, or `\times` but has lost its `\(` / `\)` delimiters.
- Prevents mutation-observer loops caused by MathJax/KaTeX output nodes.

## Question 108
The new exam package V4 stores Q108 with explicit inline LaTeX delimiters in the stem and all four options. The explanation uses display math for the conversion and calculation.

## Deployment
1. Copy the contents of the `vact-web` folder over the current local Git repository, keeping `.git/`, `.env`, and `.venv/`.
2. Commit and push the changed files.
3. Let Render Auto-Deploy or trigger Manual Deploy → Deploy latest commit.
4. No database migration or Environment Variable changes are required.

## Verification boundaries
Python compilation, JavaScript syntax, local package checks, and the real V-ACT ZIP importer were tested in the local environment. A production-browser visual test against the user's Render deployment was not possible from this environment.
