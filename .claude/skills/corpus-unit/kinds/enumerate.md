# Kind: enumerate

Implements corpus-discover step 3, "Enumerate stubs" (the pass slicing, "Number cases, not features, and not options", "A case names
an on-disk form", "References between areas"). One produce unit per area and pass. Common rules: corpus-unit.

**Brief supplies:** the area, the pass (1 = by on-disk anchor list, 2 = by source file), the area's paths and anchor slice, the
feature list for the area (`rules.md` section 0), the output folder, and any leads files to read (the other-writers track's
`findings.tsv`, `invariant-leads.md` files).

**Read (by heading or line range; the driver builds no packet for this unit):** `rules.md` sections 0, 1, 5, 6, 7; record-format sections 8 (placement)
and 11 (dimension table); the conventions heading "Where cases come from: on-disk meaning". Pass 1 never sees pass 2's output and the other way round.

## A stub

One JSON line, nothing else:

```
{"id": "P1-12", "feature": "EX-DIR", "area": "dir", "scenario": "a name of 255 characters spanning 3 entries", "anchors": ["dirent|fields|name"], "pointers": ["linux:fs/example/dir.c:421 parse_name"], "kind": "case"}
```

- `id`: `P1-<n>` or `P2-<n>` in the order found. `feature` from the area's list. `area` is required.
- `kind`: `case` (a valid form a reader must handle), `invariant` (a rule a valid image obeys; the scenario names the break: "a
  chain that loops"), `recipe` (an operation or writer behaviour that is not an on-disk form). Placement rules: record-format section 8.
- `anchors`: keys of the anchor lists (`item|group|value`). Pass 2 finds its forms in the files and then looks each form's keys up in
  the lists; a form with no key gets none.
- `pointers`: `<source>:<path>:<line> <symbol>`.

## Method

- **Number forms, not features, not options.** For each structure, field, flag and value: in how many ways can it look on disk, and
  where does the reader's interpretation change? Each form and each side of each threshold is a stub (the last valid value and the
  first invalid one). A plain-data field gets one representative stub plus its edges. A tool or mount option is never a stub. A form
  only one writer produces is a stub that names the writer in its scenario. Where a form differs by variant (type, version, size
  class), say which in the scenario.
- **An operation is not a case:** resize, convert, compact, or invisible writer behaviour is a `recipe` stub; the forms it leaves
  on disk are stubs.
- **A topic another area owns** is not stubbed: name it in your summary as a lead for that area. A record-level reference to another
  area's case is `ref:<area>/<description>`, never a guessed ID, a whole list element.
- A broken or refused form found while enumerating is a stub of `kind: invariant` (the rule, one line). A lead too thin for a stub
  goes in `invariant-leads.md` in your folder.
- If the brief names a leads file (another writers' findings), every row for your area has a stub, or a line in your summary saying
  why not.

## Before you finish

Completeness check: for each object of your slice (`rules.md` section 6), go through the dimensions of record-format section 11
and ask "could a real image fall outside every stub listed here?" Each yes is a new stub.

**Output:** `out.jsonl` (stubs in the order found, ids `P<pass>-1`, `-2`, ...), `log.md` (`READ` lines for every source file and
list; `RECORDS <n>`). **Gates:** none; the step's sampled re-review follows.
**Summary counts:** stubs by kind and by feature; leads for other areas.
