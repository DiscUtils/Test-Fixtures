# Kind: inv-lists

Script unit, corpus-invariants step 1 ("Lists"): one extractor per source list the format has, writing a TSV of check sites or
rules into `.corpus-work/<fs>/lists/invariant/`. Common rules: corpus-unit, SKILL.md. Extractors follow corpus-discover step 2.

## The brief supplies
- the list name and what it holds: the checker's problem table or message list, the reader's own checks (every site that reports
  corruption and every validation function), the checker's test suite, checksums and redundant copies, reserved fields, or the
  specification's MUST/SHALL sentences (`spec-anchors.py` does that last one: no new extractor)
- the sources and tags to read (run-facts.md), and the source files or functions in scope
- the language tooling that exists on this host (run-facts.md: Python, libclang, parsers)
- the model extractors to copy the contract from: the scripts in `.claude/skills/corpus-<fs>/scripts/anchors/` or, for another
  format, `corpus-ext4/scripts/anchors/` (read their headers and argument handling only)

## Extractor contract
- Script rules: corpus-unit, SKILL.md, "Script what repeats", and the anchors kind (`kinds/anchors.md`, "Method": narrow by text,
  a real parser for struct fields and function bodies, `REQUIRED_FROM`, the self-check; here the second count is for example
  `return -E` and error-macro sites).
- A script in your folder `<unit>/<name>.py`; the orchestrator installs it under `.claude/skills/corpus-<fs>/scripts/invariants/`
  (a session may not write under `.claude/`). Arguments: `--out`, `--src-root` (default `$CORPUS_SRC` or `~/.cache/corpus-src`),
  one `--<source>-tag` per source, and `--at-tag TAG | NAME=TAG,...` for the version survey (refs then carry `@TAG`).
- Output TSV columns `item group value key ref how notes`; `key` = `item|group|value`, unique; `ref` = `<source>:path:line symbol`.
  Group is usually the source file or table; item the function, code or message; value the line or number; `how` the condition
  tested (trimmed) and the error it raises. Where a row gives a break location, offsets and sizes are exact (`offset=4 size=4 le32`).

## What the list rows hold, by source
- Checker table: every code or message the checker knows, with its text, the condition, and whether it repairs.
- Reader checks: every site that tests stored bytes and refuses, fails, logs or falls back, and every validation helper.
  Tests on in-memory state, allocation or I/O failure stay in the list (the map sets them aside later).
- Checker tests: one row per test, with the image it damages and the repair it expects.
- Copies and checksums: each checksummed structure, each duplicated structure, each reserved or unused field group.

## Output
The extractor, its TSV, and `<unit>/out.md`: row counts per group, the self-check result, inputs absent, anything unparsed.

## Before finishing
Run the extractor from a fresh shell with only `CORPUS_SRC` set (or the default); the self-check passes; the TSV has a header,
unique keys, no empty `ref`. Log `RUN` for each run.

## Summary-line counts
rows, groups, rows with an exact offset, absent inputs; self-check passed or failed.
