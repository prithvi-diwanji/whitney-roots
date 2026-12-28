# Task

You are parsing OCR text from W.D. Whitney's *The Roots, Verb-Forms and Primary Derivatives of the Sanskrit Language* (1885) into structured JSON. Each input row has `id`, `root` (IAST), `page`, and `text` (OCR of that root's entry).

## Output

For each input row, produce a JSON object. Write the output as JSONL (one JSON object per line) to `/home/claude/whitney/BATCH_OUT.jsonl` where BATCH is the batch number.

Output schema per row:

```json
{
  "id": "<same id>",
  "root": "<same root>",
  "heading": "<the heading string, e.g. \"√gam, gach, 'go'\">",
  "gloss": "<the gloss extracted from heading, or empty>",
  "alts": ["alt_root1", ...],
  "categories": {
    "Present": { "class 1": [["form1","V.+"],["form2","RV."]], "class 2": [...] },
    "Perfect": [["form","V.+"], ...],
    "Aorist":  { "root (1)": [...], "thematic (2)": [...], "sigmatic (4)": [...], "iṣ (5)": [...] },
    "Future":  { "s-future": [...], "periphrastic": [...] },
    "Verbal":  [["form","V.+"], ...],
    "Secondary": { "Passive": [...], "Intensive": [...], "Desiderative": [...], "Causative": [...] },
    "Derivatives": [["form","V.+"], ...]
  }
}
```

## Rules

1. **Heading**: Whitney entries start with `y <root>, <alts>, '<gloss>'.` (y is OCR for √). Extract alts and gloss.
2. **Sections**: `Pres.`, `Perf.`, `Aor.`, `Fut.`, `Verb.`, `Sec. Conj.`, `Deriv.`.
3. **Present classes**: `[1.]` → class 1, `[2.]` → class 2, etc. (1-10 Pāṇinian गणs).
4. **Aorist subtypes**: Whitney's `1.` (root), `2.` (thematic), `3.` (reduplicated), `4.` (sigmatic), `5.` (iṣ), `6.` (siṣ), `7.` (sa).
5. **Future subtypes**: `1.` (s-future, लृट्) and `2.` (periphrastic, लुट्).
6. **Secondary subtypes**: `Pass.` (Passive/यक्), `Int.` (Intensive/यङन्त), `Desid.` (Desiderative/सन्), `Caus.` (Causative/णिच्).
7. **Period markers** come AFTER forms, often shared across several comma-separated forms. Apply the marker to every form between the previous marker (or section start) and this one. Normalize: `v.+` → `V.+`, `rv.` → `RV.`, `av.+` → `AV.+`, `b.` → `B.`, `s.` → `S.`, `u.` → `U.`, `c.` → `C.`, `e.+` → `E.+`. If OCR has `ev.` it almost always means `RV.`.
8. **OCR cleanup**: fix obvious character errors silently if you're sure (e.g. "gaeha" → "gaccha", "evi" → "ev" for "RV." marker). If uncertain, keep as-is.
9. **Hyphenated forms**: `-te`, `-gatya`, `gama-` keep the hyphen.
10. **Skip forms in square brackets** — those are prescribed forms, not attested; Whitney distinguishes them.
11. **Skip "etc."** — it's a continuation marker, not a form.
12. **If a section is empty or unparseable**, omit its key entirely from the categories object.

## Golden example

Input row for `gam`:
```
y gam, gach, 'go'. ...
Pres. [1.] gachati etc. v.+, -te etc. V.+ — gámanti RV., -ntu V.
[2.] gathā RV¹.
Perf. jagā́ma (jagántha [jagamitha]) jagmús etc, jagmé etc. V.+ (jagā́nvans V.+, jagmivā́ṃs B.+ ; jagamyāt etc. V.; ájagan etc. ájagmiran V.)
...
```

Target output `categories.Present`:
```json
{"class 1": [["gachati","V.+"],["-te","V.+"],["gámanti","RV."],["-ntu","V."]], "class 2": [["gathā","RV."]]}
```

Target output `categories.Perfect`:
```json
[["jagā́ma","V.+"],["jagántha","V.+"],["jagmús","V.+"],["jagmé","V.+"],["jagā́nvans","V.+"],["jagmivā́ṃs","B.+"],["jagamyāt","V."],["ájagan","V."],["ájagmiran","V."]]
```

## Important

- Be conservative: skip OCR fragments that don't look like real Sanskrit (random 2-letter things, obvious artefacts).
- Preserve accent marks (acute/grave) when the OCR has them.
- Do not invent forms that aren't in the OCR.
- Keep going even if one row is unparseable — just emit `{"id": "...", "root": "...", "heading": "...", "categories": {}}` for that row.
