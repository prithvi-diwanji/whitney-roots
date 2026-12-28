# Whitney Roots — parsing spec (faithful to the book)

You are transcribing root entries from **page images** of W.D. Whitney's *The
Roots, Verb-Forms and Primary Derivatives of the Sanskrit Language* (1885),
GRETIL accented edition. Each page image is a scan of the actual printed book.

## Golden rule
**Reproduce exactly what is printed. Add nothing, reorganise nothing, interpret
nothing.** You are a faithful transcriber, not an editor. Do not "improve",
"correct", relabel, split, or merge anything Whitney wrote.

## Source
- Parse **only from the page image** you are given. Do NOT use any OCR text.
- If a character is genuinely illegible in the scan, transcribe your best
  reading and add it to a `"uncertain"` list on that entry — do not guess silently.

## What to capture, per root entry

A root entry starts with a heading line `√ <root(s)>, '<gloss>'.` (the √ may be
printed as a hooked-y glyph). Output one JSON object per entry:

```json
{
  "roots": ["gam", "gach"],          // all root spellings in the heading, in order
  "index": 1,                         // the small number before the root, if any (1 akṣ → 1); omit if none
  "gloss": "go",                      // the quoted gloss; omit if none printed
  "see": "1 i",                       // ONLY for cross-reference stubs ("√ ay, see √ 1 i."); then no sections
  "sections": {
     "Present":   { "class 1": [ <form>, ... ], "class 2": [ ... ] },
     "Perfect":   [ <form>, ... ],
     "Aorist":    { "1": [ ... ], "5": [ ... ] },   // keys are Whitney's own sub-numbers, verbatim
     "Future":    [ ... ],                          // or sub-grouped ONLY if Whitney numbers them
     "Verbal":    [ ... ],
     "Secondary": { "Passive": [...], "Intensive": [...], "Desiderative": [...], "Causative": [...] },
     "Derivatives": [ ... ]
  },
  "notes": [ "verbatim prose sentences Whitney prints in the entry" ],
  "uncertain": [ "form or marker you could not read with confidence" ]
}
```

### A `<form>` is an object:
```json
{ "f": "gáchati", "m": "V.+", "n": 2, "doubt": true, "pr": true }
```
- `f` — the form exactly as printed, IAST with accents, **keeping Whitney's ç**
  (do NOT change ç to ś), keeping leading/trailing hyphens on compounds.
- `m` — the period marker(s) that apply to this form, exactly as printed
  (e.g. `V.`, `RV.`, `V.B.S.`, `AV.+`, `JB.`, `ÇB.`). Empty string if none.
- `n` — occurrence-count (Whitney's superscript figure, e.g. RV² → 2). Omit if none.
- `doubt` — true if Whitney prints a `?` on the form or its citation.
- `pr` — true if the form stands **inside square brackets** (grammarian-
  prescribed, not attested). Whitney brackets single forms AND whole sub-systems.

## Whitney's own conventions — reproduce, do not alter
- **Section labels**: Pres., Perf., Aor., Fut., Verb., Sec. Conj., Deriv. Early
  pages spell them out ("Present.", "Perfect,", "Verbal Adjectives and Nouns,") —
  map to the same seven section names, nothing more.
- **Sub-divisions**: use ONLY the ones Whitney marks. Present classes `[1.]`…`[10.]`
  → keys "class 1"…"class 10". Numbered aorists `1. … 2. …` → keys "1","2",…
  Secondary sub-labels Pass./Int./Desid./Caus. → those keys. If Whitney lumps
  several forms in one bracket without numbering them (e.g. `[Aor. etc. āñcīt;
  añciṣyati, añcitā.]`), keep them as ONE list under that section — do NOT split
  them into separate sections.
- **Square brackets `[ ]`** = prescribed → set `pr: true`, keep the forms.
- **Round parens `( )`** = Whitney's attested variants/side-notes → keep the forms
  (not prescribed), in order.
- **`?`** = doubt → `doubt: true`. **`etc.`** → keep as the marker text `"etc."`
  appended is NOT needed; just capture the form it sits on; a bare "etc." alone is skipped.
- **Prose notes** (sentences, "A single occurrence…", "Compare √…") → `notes`, verbatim.
- **Derivatives** are printed in multiple columns — read them left-to-right,
  top-to-bottom, as one list.

## Do NOT
- Do not add Pāṇinian labels (लट्, गण, etc.) — those are added later by a fixed table.
- Do not change ç to ś, or modernise any spelling.
- Do not drop bracketed or doubtful forms — keep them, flagged.
- Do not invent forms, markers, or sub-divisions.
- Do not skip prose notes.

## Output
Write one JSON object per entry, in printed order, to the output file you are told.
