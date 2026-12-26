# Kind: anchors

Implements corpus-discover step 2, "Extract the anchor lists by script", and conventions section 5 ("Anchor lists come from
scripts"). One script unit per anchor list (struct fields, constants and enums, tool options, mount options and ioctls, spec
layout, code pages ...). Common rules: corpus-unit.

**Brief supplies:** the list name and its destination (`lists/on-disk/`, `lists/recipe/` or `lists/invariant/`), which groups it
holds, the sources and paths it reads, the oldest tag it must run at, and the format's specifics (group names, expansion hints).

**Packet:** none. Model the extractor on one existing extractor of another format
(`.claude/skills/corpus-*/scripts/anchors/`): read its header and method, not all of them.

## What you write

- The extractor as `scripts/<name>.py` in your unit folder (headless workers cannot write under `.claude/`; the orchestrator
  installs it). It must run from the skill folder too.
- The list, written straight to its destination the brief names, `.corpus-work/<fs>/lists/<on-disk|recipe|invariant>/<name>.tsv`
  (not into your unit folder): TSV with header `item<TAB>group<TAB>value<TAB>key<TAB>ref<TAB>how<TAB>notes`. `key` = `item|group|value` (empty parts
  allowed, unique in the list). `ref` = `<source>:<path>:<line>`. `how` = how the row was found (`libclang`, `define`, `table`,
  `getopt`). Struct fields: `value` = `OFFSET:SIZE` in bytes, exact (field edits use them), `item` the struct, `group` the field.

```
fat_boot_sector	BPB_SecPerClus	13:1	fat_boot_sector|BPB_SecPerClus|13:1	linux:include/uapi/linux/msdos_fs.h:112	libclang	
```

## Method

- Narrow by text first, parse only the files that matter, with time limits. Use a real parser for struct fields (libclang, clang's
  AST dump, pycparser), never regular expressions. Expand macros to numbers (preprocessor or libclang), keeping the defining
  expression in `notes`. Prefix groups from other trees by tree name, the primary tree unprefixed.
- Arguments: `--src-root`, `--out` (or `--out-dir`), `--at-tag NAME=TAG[,NAME=TAG]` (a tag of another release: read
  `<src-root>/<name>/<tag>` when cached, else `git -C <checkout> show <tag>:<path>`). No machine paths.
- Declare per input file or table the tag from which it is required (`REQUIRED_FROM`): before it, a missing input gives one "not
  present at <tag>" row. Exit non-zero when an expected input or table is missing or a parse fails: a short list must not pass as
  complete.
- Self-check: count the items a second way (a plain text scan of the same patterns) and compare; the script prints both counts and
  exits non-zero on a mismatch.
- A specification source: the layout tables (field, offset, size) go to `lists/on-disk/spec-layout.tsv`; the MUST, SHOULD, MAY
  sentences to `lists/invariant/spec-rules.tsv` (for the invariant steps).
- Option and command lists (recipe kind) record every option of each tool with the tool name in `item`; the keys later become
  `keys.tsv` (preflight kind).

## Before you finish

Run each extractor from a fresh shell with only `CORPUS_SRC` set: at the pinned tags (exit 0, self-check agrees) and once at an old
tag of the primary tree, to show `--at-tag` works. Check row counts per group against your expectation from the source.

**Gates:** none; no review of the extractor beyond its self-check. **Summary counts:** rows per list and group, self-check result,
old-tag run result.
