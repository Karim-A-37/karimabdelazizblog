#!/usr/bin/env python3
"""
generate_cv.py
Generates d:\Projects\Blog\static\files\karim-cv.pdf from scripts/cv_ats.html
using locally installed Microsoft Edge (or Chrome) headless print-to-pdf.
"""
import subprocess
import sys
from pathlib import Path

BLOG_ROOT = Path(r"d:\Projects\Blog")
HTML_PATH = BLOG_ROOT / "scripts" / "cv_ats.html"
PDF_PATH = BLOG_ROOT / "static" / "files" / "karim-cv.pdf"

BROWSERS = [
    Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
    Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
]


def main() -> int:
    browser = next((b for b in BROWSERS if b.is_file()), None)
    if not browser:
        print("ERROR: Neither Microsoft Edge nor Chrome found for headless PDF generation.")
        return 1

    PDF_PATH.parent.mkdir(parents=True, exist_ok=True)
    if PDF_PATH.exists():
        PDF_PATH.unlink()

    cmd = [
        str(browser),
        "--headless=new",
        "--disable-gpu",
        "--no-sandbox",
        "--no-pdf-header-footer",
        f"--print-to-pdf={PDF_PATH}",
        HTML_PATH.as_uri(),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0 or not PDF_PATH.is_file():
        print("ERROR generating PDF:", res.stderr or res.stdout)
        return 1

    print(f"Generated {PDF_PATH} ({PDF_PATH.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
