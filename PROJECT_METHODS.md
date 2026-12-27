# Whitney Project — frozen methods and approved decisions

This file is the authoritative list of **what works and must not be changed without Prithvi's explicit permission.** Read it before any batch job, any new agent, or any structural change to the pipeline.

See also: `PARSE_SPEC.md` (how to transcribe an entry), `README.md` (general project notes).

---

## Frozen methods (do not change without permission)

### Parsing root entries

**SOURCE: page images only.** Per `PARSE_SPEC.md`:

> "Parse only from the page image you are given. Do NOT use any OCR text."

- The clean 245 original structured entries were done this way.
- GRETIL plain text and `pdftotext` both introduce OCR noise (letter-spacing, broken markers, column flattening). Neither may be used as the parse input.
- When re-parsing or adding new root entries, give the agent the PNG(s) at `pages/p-NNN.png` with the schema in `PARSE_SPEC.md`.

### Site navigation order

Nav strip reflects the book's own structure, in order:

```
Preface | Abbreviations | The Roots | Indexes | Additions | About | Source
```

Preface and Additions are dimmed (not built yet).

### Indexes page hierarchy

Mirrors Whitney's book:

1. **Stem indexes** (first tab) — Sections I–VII of tense- and conjugation-stems
2. **Index of Roots** (second tab) — reverse-alphabetical, pp. 258–262

Within the stem indexes: Section → Subcategory → A/B/C bucket. Preserve Whitney's own grouping.

### Faithful-to-Whitney rules

- Keep Whitney's `ç` as `ç` everywhere (do not normalize to `ś`).
- Preserve his apparatus: `[square brackets]` for prescribed-not-attested, `?` for doubt, `+` for "and later", superscript occurrence counts.
- Preserve period markers (V., B., AV., RV., C., E., S., U., etc.).
- Do not silently reclassify stems or forms.
- When the LLM notices an inconsistency, add a visible editorial note (`llm_note`) on the record — surface, don't fix.

### Pāṇinian labels (fixed table)

Section labels:
- Present → लट्
- Perfect → लिट्
- Aorist → लुङ्
- Future → लृट्
- Verbal → कृदन्त
- Secondary → सनाद्यन्त
- Derivatives → प्रातिपदिक

Secondary sub-sections:
- Passive → यक्
- Intensive → यङन्त
- Desiderative → सन्
- Causative → णिच्

Present classes 1–10 → गण names. Index subcategories carry Devanāgarī labels (see `build_indexes.py:SUBCAT_SKT`).

### Vedic VEDIC set (for the Vedic-only filter)

```
V, RV, AV, AVP, SV, VS, TS, MS, KS, K, M, B,
SB, ÇB, AB, TB, JB, PB, GB, KB, ṢB, SHB,
AA, TA, ṢA, ÇA,
S, AGS, GGS, MGS, LÇS, ÇGS, ÇÇS,
U, BU, CU, KU, MU, ÇU, KEU, PRU, TU, MAU, AU, BAU, KBU, JUB, PU
```

Vedic forms stay normal; non-Vedic are **subtly faded** (no bold, no scale change).

### Build pipeline

- `build.py` writes `whitney_browser.html`, which is **copied** to `../whitney-roots/index.html` (the main lookup).
- `build_indexes.py` writes `../whitney-roots/indexes.html` (stem + root indexes).
- About, Abbreviations: static HTML in `../whitney-roots/`.
- All served as static files by GitHub Pages. No build server.

### Webfont & styling

- Devanāgarī: **Sanskrit 2020** (`Sanskrit2020.otf`).
- Palette: maroon `#6b1e1e` (Sanskrit), cream backgrounds, subtle gold for editorial notes.

---

## Approved UI features (live)

### Main lookup tab

- 878 of 907 roots in full structured view; 29 remain flat.
- Each entry: Pres. / Perf. / Aor. / Fut. / Verb. / Sec. Conj. (Pass. / Int. / Desid. / Caus.) / Deriv.
- Vedic-only toggle fades non-Vedic forms.
- देवनागरी / IAST toggles.
- Page footer links to `whitney-roots-1885.pdf#page=N`.
- Cross-reference roots (e.g. √खा → √खन्): redirect to the referenced root with a yellow banner.

### Indexes tab — stem indexes

- Sections I–VII in Whitney's exact hierarchy.
- 4,296 stems, each with period markers and page link.
- **Hierarchical filters**: Section (top strip) → Subcategory (per-section sticky sub-nav) → Bucket (A/B/C count chips).
  - Click to narrow; click again or press × show all to restore.
  - One active per level at a time.
- Scrollspy highlights the current section in the top strip.
- Collapsible subcategories; heading + gloss + counts stay visible when collapsed.
- Search box filters by substring (IAST + Devanāgarī).
- **Vedic-only filter** (added 2026-12-28). Fades the 793 non-Vedic stems to 35 % opacity; 3,503 Vedic stems stay full-strength.
  - **Value**: lets a Vedic reader triage Whitney's indexes by period at a glance. Whitney lumps RV / AV / Brāhmaṇa / classical / epic together; the filter makes period visible without hiding anything, so a classical form is still there if it matters.
  - **Soft filter** by design: fade, not hide. Makes gap-spotting easy (if a whole bucket fades, the category is largely post-Vedic) while remaining honest about the full attestation.
- 68 LLM editorial notes flag Whitney's own inconsistencies.
- Sanskrit labels on all section and subcategory headings.

### Indexes tab — Index of Roots (sub-tab)

- 1,015 roots in Whitney's reverse-alphabetical order.
- Each root links to the main lookup entry for that root.
- Parenthetical cross-refs (`khā (khan)`) link within the Index of Roots.
- Search box filters by substring.

### Stem → root cross-links (Phase 2)

- 3,807 of 4,296 stems in the stem indexes are tap-able links to their parent root in the main lookup.
- 489 unmatched stems stay as plain text; list saved at `idx/unmatched-stems.json` for later manual review.

---

## Prithvi's working-style preferences (apply throughout)

- Discuss build/development work step by step **before** acting, not after.
- Short answers. Plain language.
- Don't change methods or sources silently.
- Call out mistakes directly; no self-abasing, no evasion.
- Sanskrit grammatical terms in Devanāgarī, not English transliteration.
- Keep lists and formatting light; headers and bullets only where they genuinely help.

---

## Change log (append to this file when something is added or revised)

- **2026-12-27** — Frozen methods list created after a GRETIL-text shortcut was caught and reverted. The 668 flat roots to be re-parsed from page images.
