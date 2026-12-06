#!/usr/bin/env python3
"""Verify that every anchor quote in a paper card appears on its claimed page.

Usage:
    verify_anchors.py PAGES.json CARD.json REPORT.json

For each field in card["card"]:
  - value "未报告" (or empty) is recorded as "skipped", no anchor required;
  - every anchor needs page (int) and quote (verbatim snippet, >= 10 chars
    after normalisation); the quote must appear in the extracted text of the
    claimed page. Matching is whitespace-insensitive and retried with all
    non-alphanumeric characters removed, so line-break hyphenation in PDF
    extraction does not cause false failures.

REPORT.json:
    {"case_id": ..., "all_ok": bool,
     "summary": {"ok": n, "failed": n, "skipped": n},
     "fields": [{"field": ..., "status": "ok|failed|skipped",
                 "anchors": [{"anchor": "p.3, §2.1, para.2",
                              "status": "ok|failed", "reason": ...}]}]}

Exit codes: 0 report written (even when anchors fail); 1 usage / IO error.
"""
import json
import re
import sys

MIN_QUOTE_CHARS = 10


def norm(text: str) -> str:
    return re.sub(r"\s+", " ", text).casefold().strip()


def squash(text: str) -> str:
    return re.sub(r"[^0-9a-z一-鿿]", "", norm(text))


def main() -> int:
    if len(sys.argv) != 4:
        print("usage: verify_anchors.py PAGES.json CARD.json REPORT.json", file=sys.stderr)
        return 1
    pages_path, card_path, report_path = sys.argv[1:4]
    try:
        with open(pages_path, encoding="utf-8") as fh:
            doc = json.load(fh)
        with open(card_path, encoding="utf-8") as fh:
            card = json.load(fh)
    except (OSError, json.JSONDecodeError) as exc:
        print(f"无法读取输入: {exc}", file=sys.stderr)
        return 1

    page_text = {p["page"]: p.get("text", "") for p in doc.get("pages", [])}
    page_norm = {n: norm(t) for n, t in page_text.items()}
    page_squash = {n: squash(t) for n, t in page_text.items()}

    report = {"case_id": card.get("case_id"), "all_ok": True, "summary": {}, "fields": []}
    n_ok = n_failed = n_skipped = 0

    for field_name, field in card.get("card", {}).items():
        value = (field or {}).get("value")
        entry = {"field": field_name, "anchors": []}
        if value is None or str(value).strip() in ("", "未报告"):
            entry["status"] = "skipped"
            entry["reason"] = "字段值为空或未报告，无需锚点"
            n_skipped += 1
            report["fields"].append(entry)
            continue

        anchors = (field or {}).get("anchors") or []
        if not anchors:
            entry["status"] = "failed"
            entry["reason"] = "有字段值但缺少锚点"
            n_failed += 1
            report["fields"].append(entry)
            continue

        field_ok = True
        for anchor in anchors:
            page_no = anchor.get("page")
            quote = anchor.get("quote", "")
            label = anchor.get("anchor", f"p.{page_no}")
            item = {"anchor": label}
            if page_no not in page_text:
                item.update(status="failed", reason=f"页码 p.{page_no} 超出论文范围")
            elif len(norm(quote)) < MIN_QUOTE_CHARS:
                item.update(
                    status="failed",
                    reason=f"引用片段过短（归一化后不足 {MIN_QUOTE_CHARS} 字符），无法核验",
                )
            elif norm(quote) in page_norm[page_no] or (
                squash(quote) and squash(quote) in page_squash[page_no]
            ):
                item.update(status="ok")
            else:
                item.update(
                    status="failed",
                    reason=f"在 p.{page_no} 未找到所引原文片段",
                )
            if item["status"] == "ok":
                n_ok += 1
            else:
                n_failed += 1
                field_ok = False
            entry["anchors"].append(item)
        entry["status"] = "ok" if field_ok else "failed"
        report["fields"].append(entry)

    report["all_ok"] = n_failed == 0
    report["summary"] = {"ok": n_ok, "failed": n_failed, "skipped": n_skipped}

    with open(report_path, "w", encoding="utf-8") as fh:
        json.dump(report, fh, ensure_ascii=False, indent=1)
    print(
        f"anchors ok={n_ok} failed={n_failed} skipped={n_skipped} "
        f"all_ok={report['all_ok']} -> {report_path}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
