# Kind: version-extractors

Script unit, corpus-version-survey step 4 (last paragraph): make the format's anchor extractors run at the survey's checkpoint
tags, then diff their output against today's lists. Common rules: corpus-unit, SKILL.md.

## The brief supplies
- the extractors to fix (`.claude/skills/corpus-<fs>/scripts/anchors/*.py` and `.../invariants/*.py`), and for each the checkpoint
  tags it failed at with the failure text (from the `notes.md` of the checkpoint units, or the first run)
- the source trees: `$CORPUS_SRC/<name>/<tag>` (default `~/.cache/corpus-src`), today's tags and the checkpoint tags
- today's lists: `.corpus-work/<fs>/lists/on-disk/`, `lists/invariant/`, `lists/recipe/`
- the existing cases and any stubs already written by checkpoint units (to avoid duplicates)

## Method
- You cannot write under `.claude/`: copy each extractor to your folder, change the copy; the orchestrator installs it.
- **An input that did not exist yet at the tag** (a struct, a file, a tool added later) is `REQUIRED_FROM` the tag that added it: at
  an older tag it gives one "not present at <tag>" row, not a failure. **An input that exists in a different form** (moved file,
  renamed struct, options parsed by a comparison chain instead of a table, a header in another directory) makes the extractor fail
  until it handles that form; a parse failure must never read as "absent". Find code by symbol, not today's file names.
- Keep today's output byte-identical: run each extractor at today's tags and `diff` against the list files. Any difference is a bug
  in the change.
- Rerun each extractor at each checkpoint tag (`--at-tag`) into `tmp/`, and diff by `key` against today's lists. Each item that
  differs (present then and gone now, or a different value) and has no case in `cases.jsonl` and no stub in the checkpoint units'
  `stubs.jsonl` becomes a stub in `stubs.jsonl`: `{"id": "S-<unit>-<n>", "feature", "area", "kind": "case", "scenario": "... (past form: <tag>)",
  "anchors", "pointers", "mistake"}` (`S-<unit>-<n>` is provisional: the orchestrator numbers the stubs with `number-stubs.py`); pointers as `<source>:<path>:<line>@<tag> <symbol>` that `check-citations.py` accepts (read its header).
- Script rules: corpus-unit, SKILL.md, "Script what repeats".

## Output
The fixed scripts; `stubs.jsonl`; `out.md`: per extractor and tag the rows, the "not present" rows, the differing items, and
"today's output identical: yes/no".

## Before finishing
Every extractor ran at every checkpoint tag it is meant for (no silent empty result); today's output is identical; `stubs.jsonl`
has no item that has a case. Log each `RUN`.

## Summary-line counts
extractors fixed, tags run, differing items, stubs written, any extractor still failing.
