# V7 → V8 Math rendering fix

The attached `vact-exam-package(1).zip` was inspected. Its passage for questions 103–105 contains valid TeX delimiters in `questions.json`; example: `\\(\\mathrm{F}^-\\)` and `\\(0{,}2\\,\\mathrm{gam}\\)`. The visible output stripping the `\\(` and `\\)` delimiters is a frontend rendering issue.

V8 changes the rendering architecture so formula source is converted to inert DOM markers before Markdown parsing. KaTeX/MathJax then render the exact TeX payload from marker attributes. This avoids Markdown consuming punctuation escapes and makes the result independent of delimiter rescanning after Markdown.

No database or environment changes are required. See `README_V8_MATH_PIPELINE.md` for deployment and regression-test steps.
