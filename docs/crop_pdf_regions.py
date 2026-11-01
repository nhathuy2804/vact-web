#!/usr/bin/env python3
"""Crop question-only image regions from a PDF using normalized page coordinates.

Install:
    pip install pymupdf pillow

Manifest example:
{
  "crops": [
    {
      "name": "question_105",
      "page": 30,
      "bbox": [0.149, 0.237, 0.896, 0.410],
      "questions": [105],
      "region_type": "question_chart"
    }
  ]
}
Coordinates are normalized fractions of the rendered page: [x0, y0, x1, y1].
Page numbers are 1-based. This script does not decide which content belongs to a
question; the manifest must be verified against the QUESTION PDF first.
"""
from __future__ import annotations
import argparse
import json
from pathlib import Path
import sys

import fitz
from PIL import Image


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("pdf", type=Path, help="Question-only PDF (not the solution PDF)")
    ap.add_argument("manifest", type=Path, help="JSON crop manifest")
    ap.add_argument("--out", type=Path, default=Path("images"), help="Output directory")
    ap.add_argument("--dpi", type=int, default=240, help="Render DPI (default: 240)")
    ap.add_argument("--quality", type=int, default=90, help="WebP quality 1-100")
    args = ap.parse_args()

    if not args.pdf.is_file() or not args.manifest.is_file():
        print("PDF or manifest file not found", file=sys.stderr)
        return 2
    if not (72 <= args.dpi <= 600):
        print("DPI must be between 72 and 600", file=sys.stderr)
        return 2

    spec = json.loads(args.manifest.read_text(encoding="utf-8"))
    crops = spec.get("crops")
    if not isinstance(crops, list) or not crops:
        print("manifest must contain a non-empty 'crops' array", file=sys.stderr)
        return 2

    args.out.mkdir(parents=True, exist_ok=True)
    doc = fitz.open(args.pdf)
    scale = args.dpi / 72.0
    for item in crops:
        name = str(item.get("name", "")).strip()
        page_no = item.get("page")
        bbox = item.get("bbox")
        if not name or not isinstance(page_no, int) or not (1 <= page_no <= len(doc)):
            raise ValueError(f"Invalid crop name/page: {item}")
        if not isinstance(bbox, list) or len(bbox) != 4:
            raise ValueError(f"Crop '{name}' must have bbox [x0,y0,x1,y1]")
        x0, y0, x1, y1 = map(float, bbox)
        if not (0 <= x0 < x1 <= 1 and 0 <= y0 < y1 <= 1):
            raise ValueError(f"Crop '{name}' bbox must be normalized in [0,1]")

        page = doc[page_no - 1]
        pix = page.get_pixmap(matrix=fitz.Matrix(scale, scale), alpha=False)
        image = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
        left = max(0, round(x0 * image.width))
        top = max(0, round(y0 * image.height))
        right = min(image.width, round(x1 * image.width))
        bottom = min(image.height, round(y1 * image.height))
        if right <= left or bottom <= top:
            raise ValueError(f"Crop '{name}' has zero area")
        crop = image.crop((left, top, right, bottom))
        target = args.out / f"{name}.webp"
        crop.save(target, "WEBP", quality=args.quality, method=6)
        print(f"Wrote {target} ({crop.width}x{crop.height}); questions={item.get('questions', [])}; type={item.get('region_type', 'unspecified')}")

    doc.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
