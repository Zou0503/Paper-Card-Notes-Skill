#!/usr/bin/env python3
"""Extract per-page text from a PDF into a JSON file.

Usage:
    pdf_pages.py INPUT.pdf OUTPUT.json

Output JSON:
    {"source": "<input path>", "page_count": N,
     "pages": [{"page": 1, "char_count": ..., "text": "..."}, ...]}

Exit codes:
    0  success
    1  usage / IO / pdftotext execution error
    2  no text layer detected (scanned or image-only PDF)
    3  unsupported input format (not a .pdf file)
    4  required tool unavailable (pdftotext from poppler-utils)
"""
import json
import os
import shutil
import subprocess
import sys

# A page of a real paper carries far more text than this; a document whose
# entire extracted text falls below this per-page average has no usable
# text layer (e.g. a scan without OCR).
MIN_AVG_CHARS_PER_PAGE = 20


def main() -> int:
    if len(sys.argv) != 3:
        print("usage: pdf_pages.py INPUT.pdf OUTPUT.json", file=sys.stderr)
        return 1
    src, dst = sys.argv[1], sys.argv[2]

    if not src.lower().endswith(".pdf"):
        print("格式不支持: 输入不是 PDF 文件", file=sys.stderr)
        return 3
    if not os.path.isfile(src):
        print(f"输入文件不存在: {src}", file=sys.stderr)
        return 1

    tool = shutil.which("pdftotext")
    if tool is None:
        print("工具不可用: pdftotext (poppler-utils) 未安装或不在 PATH 中", file=sys.stderr)
        return 4

    try:
        proc = subprocess.run(
            [tool, "-enc", "UTF-8", src, "-"],
            capture_output=True, text=True, check=True,
        )
    except subprocess.CalledProcessError as exc:
        detail = (exc.stderr or "").strip()
        print(f"pdftotext 执行失败: {detail}", file=sys.stderr)
        return 1

    raw_pages = proc.stdout.split("\f")
    # pdftotext terminates the last page with \f, leaving an empty tail
    if raw_pages and not raw_pages[-1].strip():
        raw_pages = raw_pages[:-1]

    total_chars = sum(len(p.strip()) for p in raw_pages)
    if not raw_pages or total_chars < MIN_AVG_CHARS_PER_PAGE * len(raw_pages):
        print("检测到无文字层PDF，无法提取文字", file=sys.stderr)
        return 2

    doc = {
        "source": os.path.basename(src),
        "page_count": len(raw_pages),
        "pages": [
            {"page": i + 1, "char_count": len(text.strip()), "text": text}
            for i, text in enumerate(raw_pages)
        ],
    }
    with open(dst, "w", encoding="utf-8") as fh:
        json.dump(doc, fh, ensure_ascii=False, indent=1)
    print(f"OK: {len(raw_pages)} pages, {total_chars} chars -> {dst}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
