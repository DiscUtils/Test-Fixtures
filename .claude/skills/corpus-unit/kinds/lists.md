# Kind: lists (step 2)

Script units. The lists say what the candidates are measured against, so a short list must never pass as a complete one. Four parts; the brief names one. No packet, no `out.jsonl`.

## Part extractor: one list of what is on disk or of tool options
**Brief supplies:** the list, its folder (`on-disk`, `recipe` or `invariant` under `.corpus-work/<fs>/lists/`), its groups, sources and paths, the oldest tag it must run at.

**Write** the script `scripts/<name>.py` (model: one extractor of another format, header and method only) and the list `<name>.tsv` straight into its folder:
`item group value key ref how notes`. `key` is `item|group|value`, unique. `ref` is `<source>:<path>:<line>`. `how` is `libclang`, `define`, `table`, `getopt` or `text`.
For struct fields `item` is the struct, `group` the field, `value` `OFFSET:SIZE` in bytes, exact, since edits use them:
`fat_boot_sector	BPB_SecPerClus	13:1	fat_boot_sector|BPB_SecPerClus|13:1	linux:include/uapi/linux/msdos_fs.h:112	libclang	`

- Narrow by text, then parse with a real parser (libclang, clang's AST dump, pycparser), never with regular expressions, and with time limits. Expand macros to numbers; keep the
  expression in `notes`. Groups from another tree carry the tree's name in front.
- Arguments `--src-root`, `--out`, `--at-tag NAME=TAG[,...]` (reads `<src-root>/<name>/<tag>`, else `git show <tag>:<path>`).
- Give each input the tag since which it must exist (`REQUIRED_FROM`). Before that tag it gives one row "not present at <tag>". Otherwise a missing input or a failed parse exits
  non-zero.
- Count the items a second way (a plain text scan) and exit non-zero when the numbers differ.
- A specification needs no script of its own: `spec-anchors.py` writes `on-disk/spec-layout.tsv` and `invariant/spec-rules.tsv`. Check its offsets where a section mixes structures.
- Recipe lists hold every option of each tool, the tool in `item`. They are vocabulary and are never mapped.

## Part checks: what a checker or driver tests (`lists/invariant/`)
The same contract. One list per source that the format has: the checker's problem table (code, text, condition, whether it repairs); every place where the reader tests stored bytes
and refuses, logs or falls back, and its validation helpers; the checker's test suite (the image it damages, the repair it expects); checksummed, doubled and reserved structures.
`item` is the function, code or message, `group` the file or table, `value` the line or number, `how` the condition and the error. The second count is, for example, the `return -E`
and error-macro sites. Tests of memory or I/O failure stay in the list; the map sets them aside.

## Part writers: `writers` in `sources.json`
**Brief supplies:** the suspected writers and the format's open questions about them. Edit only the key `writers`; roles and keys are in record-format section 8.
- Confirm each in its source or document at the pinned version. Add writers that the sources name; drop those that they do not support, and say so.
- `era` is the first release with the behaviour, from tags or release notes, never from memory; `until` for a driver that stopped. `pointer` is one place, not a list.
- An `option` entry only where a form needs an older writer or an option changed its default. `paths` names the files that write structures, for a writer in the primary tree.
- A closed writer has the specification as its pointer. Dump, geometry and hex tools are no writers; a checker's repair mode is one for what it writes.

**Gates:** `lint-catalog.py catalog/<fs>/sources.json --kind sources --catalog catalog/<fs>` and `check-citations.py catalog/<fs>/sources.json --sources catalog/<fs>/sources.json`.

## Part older-tags: the same lists at older releases
**Brief supplies:** the extractors, the older tags, and earlier failures. Work on copies of the scripts.
- An input that did not exist yet is `REQUIRED_FROM` a later tag. One that existed in another shape (moved, renamed, options in a chain of comparisons) must be parsed in that
  shape: a failed parse never reads as "absent". Find code by symbol.
- Today's output stays byte for byte the same.
- Compare each older list with today's by `key`. Every item that is gone or has another value, and that no case or candidate has, is a candidate line in `stubs.jsonl` (fields as in
  [enumerate.md](enumerate.md), `"kind": "candidate"`; ids `S-<unit>-<n>`, the tag in the form, pointers with `@<tag>`).

**Output:** the scripts, `stubs.jsonl`, `out.md` (per script and tag: rows, "not present" rows, differing items, today's output the same or not).

## Before you finish
Run every extractor from a fresh shell with only `CORPUS_SRC` set: at the pinned tags, and once at an old tag. Compare the rows per group with what you expect from the source. No
empty `ref`. **Counts:** rows per group, self-check, the old-tag run, inputs that are absent; writers per role; candidates written.
