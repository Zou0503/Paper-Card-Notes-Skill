#!/usr/bin/env python3
"""Suggest candidate section headings from a pages.json file.

This is a heuristic helper, not a final decision: the agent MUST confirm
each candidate by reading the surrounding text (rendering the PDF page to
an image when column order or figure placement makes extraction order
unreliable), drop false positives (table captions, running heads, reference
entries, wrapped body lines) and restore letters that two-column extraction
splits apart (e.g. "I NTRODUCTION" -> "INTRODUCTION").

Heuristics (candidate kinds):
  numbered  "I. INTRODUCTION", "3. Methods"            (IEEE/numbered styles)
  lettered  "A. Experimental Settings", "2.1 Methods"  (subsections)
  caps      all-caps lines, incl. letter-spaced small caps
  keyword   known unnumbered headings (Abstract, Results, Discussion,
            Methods, References, Data availability, ...)
  shortline unnumbered title-case / full-sentence headings typical of
            Nature-style journals: short standalone line preceded by a
            blank line or another heading, not ending in punctuation,
            followed by body text starting with a capital
  runin     run-in bold headings opening a paragraph, e.g.
            "Rat brain study. Animals were anesthetized ..."

Usage:
    suggest_sections.py PAGES.json [CANDIDATES.json]

Prints (and optionally writes) a JSON list:
    [{"page": 1, "kind": "...", "raw": "..."}, ...]

Exit codes: 0 success; 1 usage / IO error.
"""
import json
import re
import sys

NUMBERED = re.compile(r"^\s*(?:[IVXLC]{1,6}|\d{1,2})\.\s+(\S.{2,70})$")
LETTERED = re.compile(r"^\s*(?:\d{1,2}\.\d{1,2}|[A-Z])\.\s+(\S.{2,70})$")
CAPS = re.compile(r"^\s*([A-Z][A-Z .,:;'&()\-]{3,70})\s*$")
KEYWORD = re.compile(
    r"^\s*(Abstract|Introduction|Results?|Discussion|Conclusions?|Methods?|"
    r"Acknowledg\w*|References|Bibliography|Appendix( [A-Z])?|"
    r"Data availability|Code availability|Reporting summary|"
    r"Statistics and reproducibility|Author contributions|"
    r"Competing interests|Additional information)\s*$",
    re.IGNORECASE,
)

# --- shortline (unnumbered Nature-style headings) ---
SL_EXCLUDE = re.compile(
    r"(Fig\.|Figs\.|Table|Supplementary|https?://|www\.|\||Received:|Accepted:|"
    r"Published|Source data|^n\s*=|©|Copyright)", re.IGNORECASE)
SL_LITERAL = {"Article", "Check for updates", "Letter", "Review Article"}
SL_MAX_WORDS = 13
SL_MAX_LEN = 100
# --- run-in headings ---
RUNIN = re.compile(r"^\s*([A-Z][A-Za-z0-9 ,()®'\-]{2,70}?\.)\s+[A-Z][a-z]")
RUNIN_ABBR = re.compile(
    r"(Fig|Figs|Table|et al|vs|i\.e|e\.g|cf|ref|refs|Eq|Eqs|Dr|Mr|Ms|Inc|Ltd|"
    r"approx|min|max|No|nos|St|Jr|ca|resp)\.$", re.IGNORECASE)
# run-in heading prefixes typically end in a heading-like noun or a parenthetical
RUNIN_END = re.compile(
    r"(study|model|section|protocol|acquisition|imaging|experiments?|setup|"
    r"analysis|datasets?|network|pipeline|design|simulation|evaluation|"
    r"implementations?|processing|architecture|metrics|procedure|paradigm|"
    r"approach|methods?|settings|conditions|reproducibility)\.$|\)\.$",
    re.IGNORECASE)


def collapse(raw: str) -> str:
    """Undo letter-spaced small-caps extraction: 'T HE K NOWS' -> 'THE KNOWS'."""
    fixed = re.sub(r"\b([A-Z]) (?=[A-Z]{2,})", r"\1", raw.strip())
    return re.sub(r"\s+", " ", fixed)


def alpha_words(s: str) -> int:
    return len([w for w in s.split() if re.search(r"[A-Za-z]", w)])


def is_shortline(lines, i):
    s = lines[i].strip()
    if not (2 <= len(s) <= SL_MAX_LEN) or len(s.split()) > SL_MAX_WORDS:
        return False
    if not re.match(r"^[A-Z(]", s) or s in SL_LITERAL or SL_EXCLUDE.search(s):
        return False
    if s.endswith((".", ",", ";")) or (s.endswith(":") and "::" not in s):
        # headings may contain ':' mid-line but rarely end with sentence punctuation
        if not s.endswith(":"):
            return False
    if alpha_words(s) < 2 or re.search(r"[=\\×÷]", s):
        return False
    if not any(len(re.sub(r"[^A-Za-z]", "", w)) >= 3 for w in s.split()):
        return False  # formula fragments like "I x,z", "BP k C GT"
    # preceded by a blank line, page start, or another heading-like short line
    if i > 0:
        prev = lines[i - 1].strip()
        prev_heading_like = 0 < len(prev) <= 40 and not prev.endswith(
            (".", ",", ";", ":")) and alpha_words(prev) >= 1
        if prev != "" and not prev_heading_like:
            return False
    # followed by body text: next non-blank line starts with a capital/digit,
    # or the heading wraps: next line is short and the line after starts capital
    j = i + 1
    while j < len(lines) and lines[j].strip() == "":
        j += 1
    if j >= len(lines):
        return True  # end of page; let the agent judge
    nxt = lines[j].strip()
    if re.match(r"^[A-Z0-9(“\"']", nxt):
        return True
    if (len(nxt.split()) <= 10 and not nxt.endswith((",", ";"))
            and j + 1 < len(lines)
            and re.match(r"^[A-Z0-9(“\"']", lines[j + 1].strip())):
        return True  # wrapped heading, e.g. "... improve the localization" / "performance"
    return False


def main() -> int:
    if len(sys.argv) not in (2, 3):
        print("usage: suggest_sections.py PAGES.json [CANDIDATES.json]", file=sys.stderr)
        return 1
    try:
        with open(sys.argv[1], encoding="utf-8") as fh:
            doc = json.load(fh)
    except (OSError, json.JSONDecodeError) as exc:
        print(f"无法读取 pages.json: {exc}", file=sys.stderr)
        return 1

    candidates = []
    seen = set()

    def add(page_no, kind, raw):
        key = (page_no, collapse(raw))
        if key not in seen:
            seen.add(key)
            candidates.append({"page": page_no, "kind": kind, "raw": collapse(raw)})

    for page in doc.get("pages", []):
        lines = page.get("text", "").splitlines()
        for i, line in enumerate(lines):
            raw = line.rstrip()
            if NUMBERED.match(raw):
                add(page["page"], "numbered", raw)
            elif LETTERED.match(raw):
                add(page["page"], "lettered", raw)
            elif KEYWORD.match(raw.strip()):
                add(page["page"], "keyword", raw)
            elif CAPS.match(raw) and len(raw.strip()) >= 4:
                add(page["page"], "caps", raw)
            elif is_shortline(lines, i):
                add(page["page"], "shortline", raw)
                continue
            m = RUNIN.match(raw)
            prev_blank = i == 0 or lines[i - 1].strip() == ""
            if (m and 2 <= len(m.group(1).split()) <= 10
                    and not re.search(r"\d", m.group(1))
                    and not RUNIN_ABBR.search(m.group(1))
                    and (prev_blank or RUNIN_END.search(m.group(1)))):
                add(page["page"], "runin", m.group(1))

    out = json.dumps(candidates, ensure_ascii=False, indent=1)
    if len(sys.argv) == 3:
        with open(sys.argv[2], "w", encoding="utf-8") as fh:
            fh.write(out + "\n")
    print(out)
    print(
        f"# {len(candidates)} candidates; confirm each against the page text "
        "(page images when in doubt) before use",
        file=sys.stderr,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
