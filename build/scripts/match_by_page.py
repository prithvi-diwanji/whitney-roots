"""Page-anchored heading matching.

For each CSV row, use its `page` field + the OCR's page-anchor map to find a
line range, then look for the best-matching heading within that range.
"""

import bisect
import csv
import json
import re
import unicodedata
from pathlib import Path

HERE = Path(__file__).parent
OCR_LINES = (HERE / "ocr.txt").read_text(errors="replace").splitlines()


def strip_diacritics(s):
    return "".join(
        c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn"
    )


def ascii_variants(iast):
    iast = iast.lower()
    subs = {
        "ś": ["s", "9", "q", "g", "c"],
        "ṣ": ["s", "9", "f"],
        "ñ": ["n", "nj", "ni", "fi"],
        "ṅ": ["n", "ng", "fi", "u"],
        "ṇ": ["n"],
        "ṭ": ["t"],
        "ḍ": ["d"],
        "ḷ": ["l", "r"],
        "ḻ": ["l"],
        "ṛ": ["r", "ri"],
        "ṝ": ["r", "ri"],
        "ā": ["a"],
        "ī": ["i"],
        "ū": ["u"],
    }
    current = [iast]
    for char, replacements in subs.items():
        new = []
        for s in current:
            if char in s:
                for r in replacements:
                    new.append(s.replace(char, r))
                new.append(s)
            else:
                new.append(s)
        current = new
    return {strip_diacritics(s) for s in current if s}


def edit_dist(a, b):
    if a == b:
        return 0
    n, m = len(a), len(b)
    if abs(n - m) > 3:
        return 99
    prev = list(range(m + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cost = 0 if ca == cb else 1
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + cost))
        prev = cur
    return prev[m]


# Build page->line map from OCR
def build_page_anchors():
    """List of (page, line) sorted by page. Filter non-monotonic outliers."""
    anchors = []
    for i, line in enumerate(OCR_LINES):
        s = line.strip()
        if re.fullmatch(r"\d{1,3}", s):
            n = int(s)
            if 1 <= n <= 260:
                anchors.append((i, n))
            continue
        m = re.match(r"(?:\S+])?\s*Roots,\s+Verb-?f?orms?,?\s*(\d+)", s, re.I)
        if m:
            anchors.append((i, int(m.group(1))))
    # Sort by line position
    anchors.sort()
    # Keep only anchors where page and line both increase monotonically,
    # using a greedy longest-increasing-subsequence-ish filter
    filtered = []
    for ln, pg in anchors:
        if not filtered or (pg > filtered[-1][1] and ln > filtered[-1][0]):
            filtered.append((ln, pg))
        elif pg > filtered[-1][1] - 2 and ln > filtered[-1][0]:
            # Tolerant of slight jitter
            if pg >= filtered[-1][1]:
                filtered.append((ln, pg))
    # Return as (page, line)
    return sorted([(pg, ln) for ln, pg in filtered], key=lambda x: x[0])


PAGE_ANCHORS = build_page_anchors()
# Build per-page line ranges by interpolation
PAGE_LINE = {}
if PAGE_ANCHORS:
    pages_sorted = sorted(PAGE_ANCHORS)
    for i, (pg, ln) in enumerate(pages_sorted):
        PAGE_LINE[pg] = ln


def page_range(page):
    """Return (start, end) line range for a Whitney page number."""
    pages = sorted(PAGE_LINE.keys())
    # Find next anchor at or after this page
    i = bisect.bisect_left(pages, page)
    if i < len(pages) and pages[i] == page:
        start = PAGE_LINE[page]
    elif i > 0:
        # Interpolate from previous anchor
        pp = pages[i - 1]
        pl = PAGE_LINE[pp]
        if i < len(pages):
            np = pages[i]
            nl = PAGE_LINE[np]
            # linear
            if np > pp:
                start = int(pl + (page - pp) * (nl - pl) / (np - pp))
            else:
                start = pl
        else:
            # extrapolate forward
            start = pl + (page - pp) * 30
    elif i < len(pages):
        # Extrapolate backward from first anchor
        pp = pages[i]
        pl = PAGE_LINE[pp]
        start = max(0, pl - (pp - page) * 30)
    else:
        start = 0
    # End is start of next page
    if i < len(pages) and pages[i] == page:
        if i + 1 < len(pages):
            end = PAGE_LINE[pages[i + 1]]
        else:
            end = len(OCR_LINES)
    else:
        if i < len(pages):
            end = PAGE_LINE[pages[i]]
        else:
            end = start + 50
    return start, end


HEADING_RE = re.compile(
    r"""
    ^\s*
    (?:[\]\/vVy71j+\-\|\.()]{1,5})?
    \s*
    (?:(\d)\s+)?
    "?\s*
    ([a-zA-Z][a-zA-Z0-9'"]{0,11})
    \b
    """,
    re.VERBOSE,
)


def line_heading(line):
    s = line.strip()
    if not s or len(s) > 400:
        return None
    if re.match(r"^(pres|perf|aor|fut|verb|sec|deriv|caus|desid|int|pass|roots)\.?\b", s, re.I):
        return None
    # Must have a root glyph OR some strict pattern
    m = HEADING_RE.match(s)
    if not m:
        return None
    root = m.group(2).lower().replace('"', "").replace("'", "")
    if not root.isalpha() or len(root) > 10:
        return None
    # Require the line to contain a single-quote (gloss) or 'see' marker nearby
    rest = s[m.end() : m.end() + 100]
    has_gloss = "'" in rest or "‘" in rest or "’" in rest
    has_see = bool(re.search(r"\bsee\b", rest[:40], re.I))
    if not (has_gloss or has_see):
        return None
    idx = int(m.group(1)) if m.group(1) else None
    return (idx, root)


def load_csv():
    with open(HERE / "roots.csv", newline="") as f:
        return list(csv.DictReader(f))


def align():
    csv_rows = load_csv()
    # Pre-index: for each line, cache heading classification
    line_headings = []
    for i, line in enumerate(OCR_LINES):
        h = line_heading(line)
        if h:
            line_headings.append((i, h[0], h[1]))

    # For each CSV row, find best heading in its page range (± some slack)
    out = []
    last_line = -1
    for row in csv_rows:
        iast = row["root"]
        want_idx = int(row["index"]) or None
        variants = ascii_variants(iast)
        page = int(row["page"])
        start, end = page_range(page)
        # Page's natural range (no last_line constraint)
        orig_start, orig_end = start, end
        # Only honor last_line if it's still within or near the current page
        if last_line + 1 <= orig_end + 10:
            start = max(orig_start - 20, last_line + 1)
        else:
            # Reset: last_line is too far ahead, trust the page anchor
            start = orig_start - 20
        end = orig_end + 60
        # Find best heading in range
        best = None
        for ln, hidx, hroot in line_headings:
            if ln < start:
                continue
            if ln > end:
                break
            if want_idx and hidx is not None and want_idx != hidx:
                continue
            d = min((edit_dist(v, hroot) for v in variants), default=99)
            # Length-aware threshold: short strings need stricter match
            best_v_len = min(len(v) for v in variants)
            if best_v_len <= 2:
                max_d = 0
            elif best_v_len <= 3:
                max_d = 1
            elif best_v_len <= 5:
                max_d = 1
            else:
                max_d = 2
            if d <= max_d:
                penalty = (ln - start) * 0.001
                score = d + penalty
                if best is None or score < best[2]:
                    best = (ln, d, score)
                if d == 0:
                    break
        row = dict(row)
        if best is not None:
            row["ocr_line"] = best[0]
            row["match_score"] = best[1]
            last_line = best[0]
        else:
            row["ocr_line"] = None
            row["match_score"] = None
        out.append(row)
    return out, line_headings


def slice_blocks(aligned, all_heading_lines=None):
    """Slice each row's block from its start to the next root boundary.

    Boundaries are (a) the next matched/interpolated row, (b) the next heading
    line in all_heading_lines even if it was not matched to a CSV row.
    """
    n = len(aligned)
    import bisect as _bisect
    headings_sorted = sorted(all_heading_lines or [])
    out = []
    for i, row in enumerate(aligned):
        start = row.get("ocr_line")
        if start is None:
            prev_line = next_line = None
            prev_j = next_j = None
            for j in range(i - 1, -1, -1):
                if aligned[j].get("ocr_line") is not None:
                    prev_line = aligned[j]["ocr_line"]
                    prev_j = j
                    break
            for j in range(i + 1, n):
                if aligned[j].get("ocr_line") is not None:
                    next_line = aligned[j]["ocr_line"]
                    next_j = j
                    break
            if prev_line is not None and next_line is not None and next_j > prev_j:
                fraction = (i - prev_j) / (next_j - prev_j)
                start = int(prev_line + fraction * (next_line - prev_line))
                row["ocr_line_approx"] = start
            elif prev_line is not None:
                start = prev_line + 8
                row["ocr_line_approx"] = start
            elif next_line is not None:
                start = max(0, next_line - 8)
                row["ocr_line_approx"] = start
            else:
                row["text"] = ""
                out.append(row)
                continue
        # Find end: next CSV-matched line
        end_csv = len(OCR_LINES)
        for j in range(i + 1, n):
            nxt = aligned[j].get("ocr_line") or aligned[j].get("ocr_line_approx")
            if nxt is not None and nxt > start:
                end_csv = nxt
                break
        # Also bound by next heading line after start (so we don't absorb neighbors)
        end_head = end_csv
        if headings_sorted:
            k = _bisect.bisect_right(headings_sorted, start)
            if k < len(headings_sorted):
                nxt_h = headings_sorted[k]
                if nxt_h > start:
                    end_head = min(end_head, nxt_h)
        end = min(end_csv, end_head)
        block_lines = OCR_LINES[start:end]
        if len(block_lines) > 100:
            block_lines = block_lines[:100]
        row["text"] = "\n".join(block_lines)
        out.append(row)
    return out


def main():
    import shutil
    shutil.copy(
        "/mnt/user-data/uploads/c84c1f59-whitney_roots.csv",
        HERE / "roots.csv",
    )
    print(f"Page anchors: {len(PAGE_ANCHORS)}")
    aligned, line_headings = align()
    print(f"Candidate headings: {len(line_headings)}")
    matched = sum(1 for r in aligned if r["ocr_line"] is not None)
    exact = sum(1 for r in aligned if r.get("match_score") == 0)
    print(f"Matched: {matched}/{len(aligned)} (exact={exact})")
    all_heading_lines = [ln for ln, _, _ in line_headings]
    blocked = slice_blocks(aligned, all_heading_lines)
    with open(HERE / "root_blocks.jsonl", "w") as f:
        for row in blocked:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
