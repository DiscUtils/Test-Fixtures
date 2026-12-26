# Kind: writers

Implements corpus-discover step 2b, "Write the writers", with record-format section 9 (read it whole; it is short). One produce
unit that fills the `writers` list of `catalog/<fs>/sources.json`. Common rules: corpus-unit.

**Brief supplies:** the candidate writers to check (names and suspected roles), the sources already pinned, and the format's own
questions (for example whether two personalities of one driver are one writer with a setting or two writers).

**Packet:** none. Inputs: `catalog/<fs>/sources.json` (you may edit only its top-level `writers` key), the cached sources, the
extracted tool-option lists in `.corpus-work/<fs>/lists/recipe/`.

## What to write

One object per writer, keys `writer option role era pointer` (and `via`, `paths`, `until` where they apply):

- `writer`: the name records will use, spelled plainly and exactly once. `option` empty for the writer itself.
- `role`: `reference-writer` (the driver and tools that define the format, including predecessor drivers of the same format),
  `common-writer` (peers whose forms a reader will meet: another OS's driver, an independent formatter), `foreign-creator` (a tool
  that creates a form the driver then maintains), or the other roles record-format section 9 lists. Closed writers (code not
  available) get the specification as pointer; their behaviour is `unobserved` until Phase 2.
- `era`: the writer's first release that has the behaviour (a tag of its tree; `format-version:<x>` where there is no tag).
  `until` for a predecessor driver that stopped writing the form.
- `pointer`: one place in a pinned source, `<source>:<path>:<line>` or `<source>:<path> <symbol>`; never a list of files or prose.
- An option entry (`option` set) only where a form needs an older writer, or an option that appeared or changed default in one
  release (the entry's `era`).
- `paths`: for a writer in the primary tree, the files that write on-disk structures (these need coverage).

Debugging and inspection tools (dump, list, geometry viewers, interactive repair modes, hex editors) are not writers. Name the ones
you see in your summary only. A tool that writes only when asked to repair (a checker's repair mode) is a writer for the
structures it writes.

## Method

Read each candidate's source or documentation to confirm it exists at the pinned version and what it writes; add writers the
sources name that the brief did not; drop candidates the sources do not support (say so). Take the era from tags or release notes,
not from memory.

## Before you finish

`python tools/corpus/common/lint-catalog.py catalog/<fs>/sources.json --kind sources --catalog catalog/<fs>` and
`python tools/corpus/common/check-citations.py catalog/<fs>/sources.json --sources catalog/<fs>/sources.json` report no problem.
You write no `out.jsonl`.

**Gates:** those two runs, on `catalog/<fs>/sources.json`. **Summary counts:** writers per role, option rows, candidates dropped, debugging tools seen.
