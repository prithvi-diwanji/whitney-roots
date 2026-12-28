"""Parse an OCR root block into a structured dict.

Heuristic: find section markers (Pres., Perf., Aor., Fut., Verb., Sec. Conj.,
Deriv.) in the block text and split. Within each section, extract tokens that
look like forms (a lowercase word, possibly with hyphen/accent) followed by a
period marker like 'V.+', 'RV.', 'B.+', 'AV.+', 'C.', 'S.', 'U.', 'E.', etc.

OCR noise is significant, so the parser is tolerant: any token followed by a
recognizable period marker is kept.
"""

import re
from iast import to_deva


SECTION_MARKERS = [
    ("Present", re.compile(r"\bPres\.\s*", re.I)),
    ("Perfect", re.compile(r"\bPerf\.\s*", re.I)),
    ("Aorist", re.compile(r"\bAor\.\s*", re.I)),
    ("Future", re.compile(r"\bFut\.\s*", re.I)),
    ("Verbal", re.compile(r"\bVerb[.,]\s*", re.I)),
    ("Secondary", re.compile(r"\bSec\.\s*Conj\.?\s*:?\s*", re.I)),
    ("Derivatives", re.compile(r"\bDeriv[.,]\s*:?\s*", re.I)),
]


def normalize_text(text: str) -> str:
    # Join hyphenated OCR tokens — hyphen at line end OR followed by whitespace+newline.
    text = re.sub(r"-\s*\n\s*", "", text)
    # Also join hyphen-space sequences within a line that look like broken words.
    # Only when the hyphen is preceded and followed by lowercase letters.
    text = re.sub(r"([a-zāīūṛṝḷḻṅñṭḍṇśṣ])-\s+([a-zāīūṛṝḷḻṅñṭḍṇśṣ])", r"\1\2", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def split_sections(block_text: str):
    """Return {section_name: text}. First slice before first section = heading."""
    text = normalize_text(block_text)
    # Find all section positions
    hits = []
    for name, pat in SECTION_MARKERS:
        for m in pat.finditer(text):
            hits.append((m.start(), m.end(), name))
    hits.sort()
    sections = {}
    heading_end = hits[0][0] if hits else len(text)
    sections["_heading"] = text[:heading_end].strip()
    for i, (s, e, name) in enumerate(hits):
        end = hits[i + 1][0] if i + 1 < len(hits) else len(text)
        sections[name] = text[e:end].strip()
    return sections


# Period markers accepted
PERIOD_PAT = r"(?:[VRAUBSCEMK]\.\s*)+\+?"  # e.g. V., RV., AV., V.+, V.B.S.
PERIOD_RE = re.compile(r"((?:[VRAUBSCEMKvraubscemk]\.\s*){1,6}\+?)")

# Token = IAST-ish word (may contain hyphens, accents, apostrophe)
# Followed optionally by punctuation and a period marker.
FORM_RE = re.compile(
    r"""
    ([\-]?[a-zA-Zāīūṛṝḷḻṅñṭḍṇśṣḥṃ'́̀̂̋]+(?:[\-][a-zA-Zāīūṛṝḷḻṅñṭḍṇśṣḥṃ'́̀̂̋]+)?)  # form
    \s*
    (?:
        [,;:]?\s*
        (?P<period>(?:[VRAUBSCEMKvraubscemk]\.\s*){1,6}\+?)
    )
    """,
    re.VERBOSE | re.UNICODE,
)


FORM_NOISE = {
    "et", "etc", "eic", "ei", "etcic", "sec", "conj", "pres", "perf", "aor", "fut",
    "verb", "deriv", "caus", "int", "pass", "desid", "also", "and", "see", "the",
    "cans", "caus", "intens", "cf", "or", "with", "same", "under", "but", "not", "this", "that", "there",
    "which", "who", "how", "when", "then", "than", "so", "many", "note", "appears",
    "found", "has", "have", "had", "do", "does", "did", "may", "can", "could",
    "would", "should", "will", "shall", "ought", "mid", "once", "very", "only",
    "if", "no", "all", "its", "from", "its", "both", "class", "last", "is", "are",
    "was", "be", "to", "in", "on", "by", "of", "a", "an", "it", "as", "at", "re",
    "roots", "forms", "form", "primary", "derivatives", "whitney", "pres", "pass",
}

# A period marker is one of several short abbreviations for a text/period,
# possibly chained with dots and ending in '+'. Examples:
#   V., V.+, RV., AV.+, VS., TS., MS., KS., ŚB., AB., TB., B., S., U., E., C.
#   V.B., V.B.S., V.B.S.+
# The OCR often drops the R in "RV." → "ev." and the Ś in "ŚB." → "sb." or "b.",
# so we accept a wide set and let the Vedic classifier downstream sort it out.
PERIOD_ABBREVS_RE = r"(?:RV|AV|VS|TS|MS|KS|SB|ŚB|AB|TB|VP|EV|UV|V|B|S|U|E|C|M|D)"
PERIOD_TOKEN = re.compile(
    rf"""
    (?<![a-zA-Zāīūṛṝḷḻṅñṭḍṇśṣ])
    (?:{PERIOD_ABBREVS_RE}\.){{1,6}}
    \+?
    (?![a-zA-Z])
    """,
    re.VERBOSE | re.IGNORECASE,
)

# A form token: one "word" of IAST
FORM_TOKEN = re.compile(
    r"""
    (?<![a-zA-Zāīūṛṝḷḻṅñṭḍṇśṣ])
    (?P<form>[\-]?[a-zA-Zāīūṛṝḷḻṅñṭḍṇśṣḥṃ́̀̋̂']+)
    """,
    re.VERBOSE,
)


def _is_noise_form(form):
    if not form or len(form) > 40:
        return True
    base = form.lstrip("-").lower()
    # Reject forms ≤ 2 chars (OCR fragments). Real Whitney forms are 3+ chars.
    if len(base) <= 2:
        return True
    # Reject anything that looks like a mis-captured period marker
    if re.fullmatch(r"[a-z]{1,3}", base):
        # Short all-lowercase token with no vowel marks likely OCR fragment
        if base in {"ava","evi","eva","iva","ara","era","ira","ura","ora","iia"}:
            return True
    # Strip common diacritics for noise lookup
    import unicodedata as _u
    plain = "".join(c for c in _u.normalize("NFD", base) if _u.category(c) != "Mn")
    if plain in FORM_NOISE:
        return True
    # Skip tokens that look like English
    if re.search(r"(?:tion|ness|ment|ought|which|their|would|should|must)", plain):
        return True
    # Skip tokens with uppercase-only (likely abbreviations)
    if re.fullmatch(r"[A-Z]+\+?", form):
        return True
    # Skip the mis-OCR'd section labels / markers
    if plain in {"evi","evk","evl"}:
        return True
    return False


def extract_forms(section_text: str):
    """Walk the text; collect forms; when a period marker appears, assign it to
    all buffered forms since the last marker.
    """
    # Normalize whitespace
    text = re.sub(r"\s+", " ", section_text).strip()

    results = []
    buffer = []   # forms waiting for a period marker
    pos = 0
    L = len(text)
    while pos < L:
        # Try to find a period marker starting here
        pm = PERIOD_TOKEN.match(text, pos)
        if pm:
            marker = pm.group(0).upper()
            # Period marker should look like "X.", "X.+", "X.Y.", "X.Y.Z.+"
            # Reject if marker is just a 1-char letter+period and the form before
            # was a complete word ending without comma — e.g. 'Y.' as abbreviation.
            # Attach to buffer:
            for f in buffer:
                results.append((f, marker))
            buffer = []
            pos = pm.end()
            # Skip trailing punctuation
            while pos < L and text[pos] in " ,;:—()[]":
                pos += 1
            continue
        # Try to find a form token
        ft = FORM_TOKEN.match(text, pos)
        if ft:
            form = ft.group("form")
            # If this looks like the start of a period marker (single capital+period), skip
            if len(form) == 1 and pos + 1 < L and text[pos + 1] == ".":
                # Skip the period marker character (and the dot)
                pos = ft.end() + 1
                continue
            if not _is_noise_form(form):
                buffer.append(form)
            pos = ft.end()
            # Skip separator chars, but NOT hyphen — a leading hyphen can
            # mark the next form as a compound suffix (e.g. "-te", "-gatya").
            while pos < L and text[pos] in " ,;:()[]—‘’'\"":
                pos += 1
            continue
        pos += 1
    # Trailing forms with no period marker get a blank marker
    for f in buffer:
        results.append((f, ""))
    # Deduplicate while preserving order
    seen = set()
    deduped = []
    for f, p in results:
        key = (f, p)
        if key in seen:
            continue
        seen.add(key)
        deduped.append((f, p))
    return deduped


# Present classes: [1.], [2.], ..., [10.]
PRESENT_CLASS_RE = re.compile(r"\[(\d{1,2})[.,]\]")


def parse_present(section_text: str):
    """Return {'class N': [forms]} for Present. If no class marker, dump as 'forms'."""
    parts = PRESENT_CLASS_RE.split(section_text)
    # parts: [pre, class_num, text, class_num, text, ...]
    out = {}
    if len(parts) == 1:
        # No class markers found
        forms = extract_forms(section_text)
        if forms:
            out["forms"] = forms
        return out
    # Discard pre-text
    for i in range(1, len(parts), 2):
        try:
            cn = int(parts[i])
        except ValueError:
            continue
        chunk = parts[i + 1] if i + 1 < len(parts) else ""
        forms = extract_forms(chunk)
        if forms:
            out[f"class {cn}"] = forms
    return out


# Aorist subtypes: usually digits 1., 2., 3., 4., 5., 6., 7. with em-dashes between them
AORIST_SUBTYPE_RE = re.compile(r"(?:^|\s|—)\s*(\d)\.\s*")
AORIST_NAMES = {
    "1": "root", "2": "thematic", "3": "reduplicated", "4": "sigmatic",
    "5": "iṣ", "6": "siṣ", "7": "sa",
}


def parse_aorist(section_text: str):
    parts = AORIST_SUBTYPE_RE.split(section_text)
    out = {}
    if len(parts) == 1:
        forms = extract_forms(section_text)
        if forms:
            out["forms"] = forms
        return out
    # First item is text before first subtype; remainder alternates num,text
    for i in range(1, len(parts), 2):
        subn = parts[i]
        chunk = parts[i + 1] if i + 1 < len(parts) else ""
        forms = extract_forms(chunk)
        name = AORIST_NAMES.get(subn, subn)
        if forms:
            out[f"{name} ({subn})"] = forms
    return out


def parse_future(section_text: str):
    # Future subtypes are '1.' (s-future) and '2.' (periphrastic)
    parts = re.split(r"(?:^|\s|—)\s*(\d)\.\s*", section_text)
    out = {}
    if len(parts) == 1:
        forms = extract_forms(section_text)
        if forms:
            out["forms"] = forms
        return out
    for i in range(1, len(parts), 2):
        subn = parts[i]
        chunk = parts[i + 1] if i + 1 < len(parts) else ""
        name = {"1": "s-future", "2": "periphrastic"}.get(subn, subn)
        forms = extract_forms(chunk)
        if forms:
            out[f"{name}"] = forms
    return out


def parse_secondary(section_text: str):
    # Secondary has sub-labels: Pass. (Passive), Int. (Intensive), Desid. (Desiderative), Caus. (Causative)
    sub_pat = re.compile(
        r"\b(Pass(?:ive)?|Int(?:ensive)?|Desid(?:erative)?|Caus(?:ative)?)\.?[:,]?\s*",
        re.I,
    )
    parts = sub_pat.split(section_text)
    out = {}
    if len(parts) == 1:
        forms = extract_forms(section_text)
        if forms:
            out["forms"] = forms
        return out
    for i in range(1, len(parts), 2):
        label = parts[i].lower()
        name = {
            "pass": "Passive", "passive": "Passive",
            "int": "Intensive", "intensive": "Intensive",
            "desid": "Desiderative", "desiderative": "Desiderative",
            "caus": "Causative", "causative": "Causative",
        }.get(label, label.capitalize())
        chunk = parts[i + 1] if i + 1 < len(parts) else ""
        forms = extract_forms(chunk)
        if forms:
            out[name] = forms
    return out


def parse_block(text: str):
    sections = split_sections(text)
    result = {"heading": sections.get("_heading", ""), "categories": {}}
    cats = result["categories"]
    if "Present" in sections:
        p = parse_present(sections["Present"])
        if p:
            cats["Present"] = p
    if "Perfect" in sections:
        forms = extract_forms(sections["Perfect"])
        if forms:
            cats["Perfect"] = forms
    if "Aorist" in sections:
        a = parse_aorist(sections["Aorist"])
        if a:
            cats["Aorist"] = a
    if "Future" in sections:
        f = parse_future(sections["Future"])
        if f:
            cats["Future"] = f
    if "Verbal" in sections:
        forms = extract_forms(sections["Verbal"])
        if forms:
            cats["Verbal"] = forms
    if "Secondary" in sections:
        s = parse_secondary(sections["Secondary"])
        if s:
            cats["Secondary"] = s
    if "Derivatives" in sections:
        forms = extract_forms(sections["Derivatives"])
        if forms:
            cats["Derivatives"] = forms
    return result


if __name__ == "__main__":
    # Smoke test on the gam block from the OCR
    import json
    with open("root_blocks.jsonl") as f:
        for line in f:
            row = json.loads(line)
            if row["id"] == "195":  # gam
                print(row["text"][:1500])
                print("---")
                parsed = parse_block(row["text"])
                print(json.dumps(parsed, ensure_ascii=False, indent=2))
                break
