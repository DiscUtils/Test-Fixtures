# Kind: coverage-skim

Implements corpus-discover step 8, "Source coverage", item 3: a Haiku unit per directory skims the files no anchor name was found
in, and sets aside those that cannot affect the on-disk format. Common rules: corpus-unit.

**Brief supplies:** the file list (`.corpus-work/<fs>/coverage/files-skim.tsv`: `tree<TAB>path<TAB>lines<TAB>signals`), the unit
slug, the directory it covers.

**Packet:** none. The checkout is under `$CORPUS_SRC/<source>/<version>/` (versions in `catalog/<fs>/sources.json`). Do not edit
`catalog/`.

## Method

For each file, look at its name and its first 40 lines (more only when needed):

- **Set aside** if it cannot affect the on-disk format or what a reader does with it: build glue, makefiles, translations, man pages
  that only restate options, harness code, in-memory-only code, licence text. Nothing is set aside by a rule fixed in advance:
  test suites, tables and documents are judged by content (a test fixture generator, a conversion table, or a format document is
  not set aside).
- **To read** if it may describe or touch on-disk bytes: it writes or reads image bytes, wraps a compressor, writes a table,
  documents a format, or you are unsure. When unsure, list it for reading.

## Output (your folder)

- `skipped.tsv`: `tree<TAB>path<TAB>reason`, a short reason per set-aside file (the orchestrator appends it to `sources-skipped.tsv`).
- `to-read.tsv`: `tree<TAB>path<TAB>why`, the files to read.
- Every file of your list is in exactly one of the two. `log.md`: `RECORDS 0`. Do not log `READ` lines: a skim is not a read, and
  `coverage.py` counts only `READ` lines as read.

## Before you finish

Script check: |skipped| + |to-read| = |your list|, no duplicates, no file outside your list.

**Gates:** none; a Sonnet re-review samples set-aside files (conventions section 0, "Review rounds"). **Summary counts:** files set
aside, files to read.
