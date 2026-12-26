# Break files

One file per element of an invariant's `break` list: `UDF-INV-VDS-017-b0.py` is element 0 of UDF-INV-VDS-017. `breakcheck.py` builds the
base, makes the break, checks that it is the one the record describes, and runs udfinfo 2.3 and Linux 7.3 on the unbroken and the broken
image. Python assignments only (functions for values are fine). A file states what the RECORD says; what the run shows goes in the results.

```python
ID = 'UDF-INV-AD-001'; ELEMENT = 0
BASE = 'UDF-AD-004-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='fe:/f', offset=56, size=8, value=lambda v: v.num('fe:/f', 212, 4) + 1, old=100)]
SUBJECT = '/f'
```

| Name | Meaning |
|---|---|
| `BASE`, `IMAGE` | recipe of `recipes/` that makes the base, and which of its images (default `'img'`). For the record's `fresh image`: `BASE = 'fresh image'` and a `HOST` or `GUEST` script as in a recipe, made as the record's `how` says |
| `EDITS` | one dict per edit of the record, in its order: `at` (locator), `offset`, `size`, `value` (int, little-endian; bytes; or a function of the unbroken image) and, where the record says what the base holds, `old` |
| `CHECKSUM` | the record's word. `recompute`: every tag over the edited bytes, inner ones first (a FID, then the file entry whose ICB holds it; the CRC over the CRC length the tag states). `leave-stale`: the tag of the edited descriptor stays, the ones around it are recomputed. `none`: nothing. A CRC or checksum byte that an edit writes is never recomputed |
| `PREP` | function that makes room before the edits (moves, copies, inserted structures): `v.put(at, offset, bytes)`, `v.copy(from, to)`, `v.seal(at)`, `v.free(n)`, `v.lbn(at)`, `v.at(at)` |
| `OPTIONS` | mount options for all entries (default none) |
| `SUBJECT` | path the break is met on; it is looked up even when its directory no longer lists it, so give the file, not the directory |
| `WRITE` | operations after the read-write mount, needed when the record has a `write` entry; `[]` is mount and unmount only |
| `CONTROL` | for `uses-redundant-copy`: edits that break the other copy. Proved when that alone changes nothing and both together do |
| `ENTRIES` | `{index in expected.reader: dict(opts=, mode='ro' or 'rw' or 'any', state=function)}`. `state` brings the volume, base and broken alike, into the condition the entry's `depends_on` names (a free count of unknown, a spare packet in use) |
| `SAYS` | patterns `path:attribute` (fnmatch) of walk differences that are only the broken field's own value, such as `/f:mtime` |
| `NOTE` | anything a reader of the results needs |

Keys of an edit for what is not plain, each with the reason as text: `extra` (an edit the record has only in its prose), `why` (offset, size or value
differ from the record's), `struct_ok` (the descriptor is not the one the record names), `same_ok` (the write changes nothing); and
`tag` = one of the CHECKSUM words for this edit alone.

`at` and `v`: the locators are in the header of `udfwhere.py`. `v.get(at)` gives bytes, `v.num(at, offset, size=4)` a number, `v.bs` the block size.
All locators are resolved before the first edit. `at+N` counts N bytes into a structure (`fid:/a+38` is the identifier of a FID without
implementation use).

Write operations: `create p`, `write p offset n`, `append p n`, `truncate p n`, `fallocate p offset n`, `mkdir p`, `rmdir p`, `unlink p`, `rename a b`, `link a b`,
`symlink target p`, `mknod p mode major minor`, `chmod p mode`, `chown p uid gid`, `utime p seconds`; each a list, `['rename', '/a', '/b']`.

## Results

Columns: id, element, side (reader, checker, or break), entry (index in the record's list), path, recorded, observed, verdict, other_checks, facts.

| Verdict | Meaning |
|---|---|
| `agree` | the recorded word is among the observed ones |
| `differs` | it is not, or udfinfo's lines lack the record's `problem` text, or the read-write mount is refused and no entry says so |
| `fill-in` | the record says `unobserved`; `observed` is the value |
| `unclear` | decide by hand: no `CONTROL`, no `WRITE`, the base does not do what the entry needs |
| `bad-edit`, `base-fails` | the break was not run; the file (or the record) is to be corrected |

Several words can be true at once, the first being the strongest. How they are decided, always against the same run of the unbroken base:
`refuses` the mount fails. `read-only-only` only the read-write mount fails or comes up read-only. `error-on-access` a new error in the walk or the
write. `goes-read-only` the mount turned read-only. `uses-redundant-copy` by CONTROL. `warn-continue` a new kernel message at warning level or
worse; what Linux says while it tries smaller block sizes than the volume's is left out. A reader's messages
include those of the unmount after a read-only mount: Linux looks at some fields only when it drops the inode. `other-result` no error, but the walk differs beyond `SAYS`.
`crashes` an oops or panic in two boots. `hangs` a hang in two boots, or a directory listing that never ends (cut off by the script); a later read entry is then `not reached` and unclear. `not-detected` none of these. udfinfo: `abort` exit not 0 with nothing printed, `report-only` new lines on
stderr or an exit not 0, else `not-detected`.

An entry with `depends_on` that names only ro or only rw is judged by that mount; one that names both or none by both. A `write` entry is judged by
the read-write mount, the write, the walk after it, the unmount and a second, read-only mount.

`other_checks`: messages that the records give to other invariants than this one and its `also_breaks`, with those IDs: a missing
`also_breaks`, or only a message that follows from the first. The JSON of the element holds every walk, message and udfinfo line.

## Running

As root in WSL, from the repository root; the options are in the header of `breakcheck.py`:

    nice -n 19 python3 -I tools/corpus/udf/buildcheck/breakcheck.py --editor <udfedit.py> --ids UDF-INV-VDS,UDF-INV-AD-001 --out results.tsv
    nice -n 19 python3 -I tools/corpus/udf/buildcheck/breakcheck.py --editor <udfedit.py> --cases --ids UDF-VDS-011-r0 --out cases.tsv

`breaks/selftest/` holds elements with a known outcome, one per way to go wrong (a false record, an edit that changes nothing, a wrong structure, wrong
old bytes). They run with every start; the two that crash and hang the guest only with `--ids SELFTEST` (add `--run-timeout 5`). A wrong
outcome prints `SELFTEST FAILED` and exits 1; the other rows are then not to be trusted.
