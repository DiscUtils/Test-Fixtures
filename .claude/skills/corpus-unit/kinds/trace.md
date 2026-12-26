# Kind: trace

Implements corpus-discover step 3b, "Trace the builds and the readers". One produce unit per tool area (a tool and the options the
area's stubs use) or per reader area (the reader code the area's `expected` results and invariant checks rely on). Traces come
before elaboration: a record's `build` and `expected` are checked against them. Common rules: corpus-unit (45 turns at most for a
trace unit; search first, read by line range, note in `tmp/notes.md`).

**Brief supplies:** the tool or reader, the options, operations, bases or checks to trace (the list this unit owns), the tag, any
`older:` eras to trace at their own tags, and the output name.

**Read (by heading or line range; the driver builds no packet for this unit):** `rules.md` sections 0, 3, 5, 6 (what a reader outcome is, reference kinds, objects).

## Output

The trace, written straight to `catalog/<fs>/traces/<name>.md` (the name the brief gives; no copy in your folder, nothing for the orchestrator to move; the step runs with `"output": "none"`). One `##` heading per option, operation,
base or reader check, named by its option key, operation, case ID or check (`## mkfs.x:-F`, `## base: mkfs.x -F 12, 1440 KiB`,
`## check: name checksum`), so `packets.py --traces` hands each record only the sections it names. Every claim has a pointer
`<source>:<path>:<line> <symbol>`. What the code cannot settle is `unobserved`, never guessed.

## Writer or tool trace, under each heading as it applies

- the path from the option or entry point to the write: the functions on the way;
- every **guard** (refusal, early return, silent skip, fallback, clamp) and the condition that triggers it;
- every **default** taken from elsewhere (a profile, another option, the image size, the block size);
- **what it writes**: structures, fields, values, size and layout of the result (for an image creator: file length, where each
  structure lands). Follow a value to the write that puts it on disk, not to an in-memory setter, and follow helpers outside the
  source paths when the value goes through them;
- the **parameter rules**: which options combine, which are refused.

A closed tool with no code: trace from its documentation, each claim marked `documented`. A build with an `older:` era is traced at
the tag it names (fetch it into the cache); if it cannot be fetched, say `unobserved` in the trace.

**Base layouts.** For every base a field edit starts from (a case ID, or a fresh image with named writer and options), record the
layout under the base: each structure with offset, size and checksum, and the file length. "A fresh image" without writer and
options is not a base. If the only writer of a base is closed and no dump exists, rebase the edit on an open writer's base where
the form allows it; otherwise locate by a reference kind and its `locators.tsv` row, never a literal offset.

## Reader trace

Branch by branch, every check, refusal, repair and choice the area's stubs need an outcome for: the branch, its condition, what the
reader does (refuse the open, warn and continue, hide or skip the entry, return an error on access, repair), and the compile-time
or mount-option switches that change it, plus helpers outside the source paths that decide an outcome. The checker is a reader for
this purpose. For a closed reference reader the trace is the specification's reader rules (MUST, SHOULD, MAY and footnotes) plus
every outcome the vendor documents (error codes, validation results), read page by page; the rest is `unobserved`.

## Before you finish

Every item the brief lists has its section (or one line saying the code has no such option or check); every claim has a pointer.

**Gates:** none. **Summary counts:** sections written, `unobserved` claims, items without code.
