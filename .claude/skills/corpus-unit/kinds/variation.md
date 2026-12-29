# Kind: variation

Implements corpus-discover step 5, "Partition each object's variation": the completeness criterion. One produce unit per object
(record-format section 11; `rules.md` section 6 lists the objects and their granularity). Common rules: corpus-unit.

**Brief supplies:** the object, its slug (lower case) and features.

**Read (by heading or line range; the driver's only packet for this unit is `set-aside.tsv`, when there is one):** record-format sections 11 (fixed dimensions, the boundary rule, a worked example) and 8 (placement);
`rules.md` sections 0, 6, 7; the catalog `cases.jsonl` and `invariants.jsonl` (read only the records of the object's features,
filtered by script on `feature`, skipping `"status": "retired"`; use `id`, `scenario`, `variants`, `rule`); the on-disk struct list
`.corpus-work/<fs>/lists/on-disk/` (struct rows); traces by heading only where a class needs them. Do not edit `catalog/`.

## Write `rows.tsv`

Header `object<TAB>dimension<TAB>class<TAB>kind<TAB>basis<TAB>ids` (columns as record-format section 11 defines):

1. **Member rows:** every struct of the on-disk struct list, in every tree, that belongs to the object.
2. **Every dimension** of section 11, with its classes, or one `n/a` row with its reason. Each dimension has exactly one `typical:`
   class. Apply the boundary rule: each side of each threshold is a class.
3. Each class names the case or invariant IDs that hold it (`ids`, comma-separated), an `out-of-limit` invariant, or a new stub.

```
volume	block count	typical: 16 to 4096 blocks	case	valid range	EX-VOL-003,EX-VOL-004
volume	block count	exactly 4097	case	first value of the next layout	V-volume-2
```

`kind` is `case`, `invariant`, `out-of-limit` or `n/a`: what holds the class, never `typical` or `boundary`.

## A class with no ID

`set-aside.tsv` in your folder (`form<TAB>pointer<TAB>why`, when the driver's line names it) lists the forms that the enumeration
passes dropped because no reader mistake could be named. A class that is one of them gets no stub: it points at the record of the nearest
class. Write a stub for it only with a mistake that answers the `why`.

Search the catalog for the form under other wording first: a stub for a form that has an ID is a duplicate. Otherwise write a stub
to `stubs.jsonl` in your folder: `{"id": "V-<object>-<n>", "feature", "area", "scenario", "anchors", "pointers", "kind":
"case|invariant|recipe", "mistake"}` (`mistake`: kind `enumerate`; a class for which you can name none points at the record of the nearest class) and put `V-<object>-<n>` in the row's `ids`. The orchestrator numbers the stubs (`number-stubs.py`) and
rewrites the rows; the stubs are elaborated like step 4's.

## Before you finish

Completeness check, per dimension: "could a real image fall outside every class listed here?" Each yes is a new class. Check that no
`n/a` lacks a reason.

**Output:** `rows.tsv`, `stubs.jsonl` (empty when none), `log.md` with `READ` lines and `RECORDS <n>` = lines of `stubs.jsonl`.
**Gates:** none, and no re-review: `variation.py` reports gaps afterwards, and the stubs are reviewed when they are elaborated. **Summary counts:** rows by dimension, classes, classes with
new stubs, `n/a` dimensions.
