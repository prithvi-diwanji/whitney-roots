# Whitney's Roots — build directory

Everything the site is built from.

## data/
Live snapshots extracted from the published HTML. Rebuildable from these.

- `roots_all.json` — 907 root entries (devanāgarī, iast, root name, gloss, status, rendered HTML, seq)
- `stems_all.json` — 4,296 stems in the Stem Indexes (deva, iast, marker, page, parent root link)
- `index_of_roots.json` — 1,015 alphabetical roots

## source/
Primary inputs.

- `root_blocks.jsonl` — 907 heading blocks cut from GRETIL text
- `gretil_text.txt` — accented GRETIL text of Whitney's Roots
- `batches/` — per-batch parsing outputs (earlier run)

## scripts/
Build pipeline.

- `build.py` — main lookup page (index.html)
- `build_indexes.py` — Indexes page (indexes.html)
- `iast.py` — IAST ↔ Devanāgarī helpers
- `parse_block.py` — one-block LLM parser
- `parser_prompt.md` — the parser prompt
- `match_by_page.py` — stem → parent-root matcher
- `PARSE_SPEC.md` — frozen parse spec (page images only)

## legacy-batches/
Earlier run's batch outputs (`batch_00.jsonl` ... `batch_45.jsonl`). Kept for provenance.
