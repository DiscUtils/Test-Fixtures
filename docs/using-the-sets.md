# Using the fixture sets in a test

This page is for someone who tests a reader of disk images (a library, a driver, a tool) with the sets of this repository and knows nothing
else about the project. A set is a folder `images/<format>/`; the disks themselves are release files.

## What a fixture is

| File | What you need it for |
|---|---|
| `<name>.manifest.json` | the index: the disks with size and SHA-256, the listing, and `expect`, what a right reader does |
| `<name>.view.jsonl` | the listing: what Linux shows of the disk, after it has replayed the volume's log where there is one, one JSON object per line. The first line is the volume, each other line one object by its `path` |
| `<name>-img0.vhdx` | the disk, a VHDX container (`qemu-img convert -O raw` gives the plain disk). The one with the role `image` is the one to open |
| `<name>.readme.md` | what the disk is for, in words |

A manifest's `sector_size` is the sector size of its disks in bytes, 512 or 4096; without it the size is 512. A VHDX does not tell it here
(the container has 512-byte sectors either way), so give it to your reader.

A release file is the same file as `.zst`. `python tools/corpus/common/verify-manifest.py <manifest>... --images <folder>` checks what you have.

## The `expect` block

A disk that has to be refused:

```json
"expect": {
  "open": "refuses",
  "cases": [{
    "id": "FAT-INV-BPB-005",
    "volume": true,
    "edit": "set bpb+root_entries 511",
    "result": "refuses",
    "mistake": "rounds the root's sectors down (root-entries-any: a volume that is none, with 8 names in it)",
    "proven": false,
    "unproven": "gate"
  }]
}
```

`open` is `ok`, `refuses`, or `unlisted`: the volume has to open, and there is no listing because Linux does not open it. `ok` can stand beside `linux: refuses`: then a lenient reader opens what Linux does not. Then comes one entry for each thing that the disk was made to test; a disk can hold many. The disk may
contain other forms too: they are in the listing, and have no entry.

| Key | Meaning |
|---|---|
| `id` | the case. An `INV` in it: the disk is broken on purpose. Otherwise the form is valid |
| `paths` or `volume` | the objects it is about (a folder stands for all below it), or `"volume": true` for the whole disk |
| `boot` | only beside `volume` and `error-on-access`: the fault is in the disc's boot catalog (`true`) or in these of its entries (the `boot` numbers of the listing's boot lines). A strict reader reports it there; every object of the listing reads, and the volume opens. The code below does not check the report: your test does, if your reader reads boot catalogs |
| `holds`, `edit` or `form` | what is on the disk: a rule over its fields (`&` and, `\|` or, `!` not; `catalog/<format>/facts.md` explains the names), the exact edit that broke it, or words |
| `result` | `reads-as-valid`: as listed. `error-on-access`: the volume opens, these objects give an error where the listing has one, the rest is as listed. `refuses`: the volume does not open |
| `lenient` | only beside a fault in `result`: what a reader gives that reads on there, below. Without it, `result` is the only right answer |
| `basis` | what the answer rests on: `written`, the build put it there; `defined`, the format's specification or reference code says it; `agreed`, several programs do; `single`, one does. Without it: Linux's answer, which is enough where nothing speaks against it. An agent checked each case against these sources, in that order, on 26 December 2026 |
| `mistake` | what a wrong reader does. For you, when the test fails; no test should depend on it |
| `proven`, `unproven` | whether a reader with that mistake was run and caught here, else why not. An unproven entry is still a right answer. It says that the disk may let the mistake pass |

**Strict and lenient.** A case has one right answer. The only split is over a fault, such as a checksum that does not match: a strict reader reports it, and a lenient one
does not check, or carries on. `result` is then the strict answer, and `lenient` the other one, with its values (a made-up case):

```json
{"id": "X-INV-CSUM-001", "paths": ["/a"], "edit": "the inode's checksum ^= 1", "result": "error-on-access",
 "lenient": [{"path": "/a", "field": "errors", "value": null}, {"path": "/a", "field": "size", "value": 5},
             {"path": "/a", "field": "content", "value": {"sha256": "2cf2...", "holes": []}}]}
```

- `lenient` is a list of changes to the listing (with `right`), each in the form of `right` below, and the outcome is compared in full. An empty list: the listing as it stands. Then the objects at
  `paths` have data in the listing, and a strict reader gives an error for them.
- With `"result": "refuses"` a strict reader does not open the volume, and `open` says `refuses`. A lenient one gives the listing with the changes: Linux's where `linux` has `ok`, else
  the lines in `right` and `lenient`, which are then all there is.
- Your reader may be strict for one case and lenient for another. For one case it is one of them: if it gives an error at one of the objects, it is held to the strict answer.
- `lenient` can give an object `errors` with a value, such as `{"read": "EIO"}`: that object fails for a lenient reader too. It has to be there with an error, whichever, and with the fields that the answer gives;
  its content is not asked for. Of a folder that fails so, the listing with the changes says what is in it. An error at such an object does not tell which answer your reader is held to.
- Each of the `paths` is one object that fails. The path `volume` stands for the volume's own fields: a strict reader gives null for those that `lenient` has a value for.
- `{"path": "/8", "optional": true}` in `lenient` or `right`: your reader may list this object or leave it out (a folder: with all below it), and both are right. If it lists it, it has to
  have it right, with the values of the listing and of the other changes. One answer, except for that object. A reader of manifests that does not know the word must not go on: ignored, it makes the object a required one.
- A test for strict readers alone calls `check(..., strict=True)`: then `lenient` counts for nothing. The default takes either.
- A bad checksum with a sound second copy is no split: the listing has what the second copy says.

**A fault reported for more than the damaged part.** Only the damaged part has to fail. A reader that reports the fault for a folder above it, or for the whole volume, is right too when every entry of the disk is a
fault, with or without `lenient`. As soon as one entry is `reads-as-valid`, it is wrong, since what that case is about can be read. It may never list an object that is not on the disk.

**Where Linux is wrong.** The listing is what Linux shows. `right` corrects it: `{"path", "field", "value"}` is the right value of a field, `{"path", "absent": true}` an
object that is not there, `{"path", "line"}` one that Linux leaves out, `{"path", "optional": true}` one that a reader may leave out (above); `case` names the case. The code below applies them first. `linux` has Linux's own word where
`open` has another. With `nth` a correction is about that one of several lines with the path, and a `line` with it is one more of them. A field whose right value is `null` is one that the disk does not have: your reader gives `null` or leaves it out.

`not_compared` names fields that say something about the running Linux and not about the disk (free counts, mount options), and as an object with `field` one that is left out for one `path` or one `type` of object, as the format does not store it there or nothing defines it. With `"below": true` it is about every object below the folder `path`, and not about the folder. With `"nth": 2` it is about
the second line with that path, see "Several lines with one path". The field `name`: the object has to be there, and may have any name in its folder; with `below`, everything
below that folder has to be there with its fields, as the same tree under any names (encrypted names without the key). The folder's own name counts. They are left out, except for an object of which `right` or `lenient` gives that field.

A disk is refused or opened as a whole. So where one entry has `refuses`, a strict reader refuses the disk with all its other cases. Report those as not tested.

## The test

One test per fixture. The listing shows the volume after a replay of its log, as a mount does. A reader that does not replay logs fails the disks whose log changes something, and
that is the right verdict: it shows such a volume wrongly. Some disks have a log that is broken so that it cannot be replayed. A strict reader refuses them. Where Linux tries the replay and
refuses the disk, the listing has no objects and `lenient` carries every line; where it would not get to replay the log (`linux` is `ok`), the listing is the volume without its log, which is
what a lenient reader shows.

Bring what your reader gives into the form of the listing: `None` when it refused the volume, else a list of dicts, the volume first, then each object with its
`path` and the fields that your reader has. An object that failed has `"errors": {"read": "what it said"}`, with the operation's name. `differences` and the
rest are here in full; `tools/corpus/common/tests/fixture/test_guide.py` runs this code as it stands on this page.

```python
import collections, hashlib, itertools, json

OPERATIONS = ("lstat", "open", "read", "seek", "readdir", "readlink", "getxattr", "listxattr")

def check(expect, listing, mine, strict=False):
    """The wrong answers, as (case ids, path, what). Empty: the reader is right. strict: a lenient answer is wrong too."""
    listing = [x for x in listing if "boot" not in x]           # boot entries are no objects, and are not compared
    mine = mine and [x for x in mine if "boot" not in x]
    entries = expect["cases"]
    refused = [e for e in entries if e["result"] == "refuses"]
    opened = not strict and refused != [] and all("lenient" in e for e in refused)     # a lenient reader opens what has to be refused
    everyone = [e["id"] for e in entries]
    only_faults = entries != [] and all(e["result"] != "reads-as-valid" and "boot" not in e for e in entries)
    word = expect["open"]
    if word == "refuses" and mine is not None and not opened:
        return [(everyone, "volume", "opened, and has to be refused")]
    if mine is None:
        return [] if word == "refuses" or only_faults else [(everyone, "volume", "refused, and has to open")]
    mild = refused if opened else []                          # the entries for which this reader is held to the lenient answer
    if not strict:
        listed = held_to(expect, listing, entries, mild)[0]
        mild = mild + [e for e in entries if "lenient" in e and e["result"] == "error-on-access" and not reports(e, listed, mine, entries)]
    listing, fixed, faults, forced = held_to(expect, listing, entries, mild)
    faults = faults if only_faults else set()                 # a folder above may fail instead: nothing sound is hidden by that
    hard = [e for e in entries if e not in mild]
    right_by, wrong = by_path(listing), []
    mine_by = any_name(expect, right_by, by_path(mine))
    changes = expect.get("right", []) + [x for e in mild for x in e["lenient"]]
    spared = [x["path"] for x in changes if "optional" in x and x["path"] not in mine_by]     # the reader may leave these out
    for path, right, got in to_compare(hard, forced, still_failing(mild), right_by, mine_by):
        if not got and any(covers(p, path) for p in spared):
            continue
        if not right and word != "ok" and not opened:
            continue                                      # only the objects of `right` are known
        ways = []
        for pairs in pairings(right, got):
            ways.append([])
            for r, g in pairs:
                said = {**fixed.get((path, None), {}), **fixed.get((path, place(r)), {})}
                ways[-1] += [what if field or not right or not got else f"there {len(got)} times, and has to be {len(right)}"
                             for field, what in differences(hard, path, r, g, said)
                             if (field in said or not left_out(expect, path, field, r))
                             and not (field == "errors" and above(path, got, faults))]
            if not ways[-1]:
                break
        wrong += [(owners(entries, path), path, what) for what in dict.fromkeys(min(ways, key=len))]
    return wrong

def held_to(expect, listing, entries, mild):
    """What the reader has to give when it is lenient for the entries `mild` and strict for the others: the listing, {(path, which line): {field: value}}
    of the values that the block gave it, the paths where a strict reader reports a fault, and those of them where the listing has no error."""
    if any(e["result"] == "refuses" for e in mild):           # opened: what Linux lists counts, where it opens the volume too
        expect = {**expect, "open": expect.get("linux", "refuses")}
    listing = corrected(expect, listing)
    hard = [e for e in entries if e["result"] == "error-on-access" and e not in mild]
    split = [e for e in hard if "lenient" in e]
    changes = [x for e in mild for x in e["lenient"]]
    changes += [{"path": "volume", "field": f, "value": None} for e in split for f in of_volume(e)]
    faults = {p for e in hard for p in faults_of(e, listing, entries)}
    said = {p for e in split for p in faults_of(e, listing, entries)}
    first, *lines = applied(changes, listing)
    forced = {line["path"] for line in lines if line["path"] in said and not fails(line)}
    still, given = still_failing(mild), {(x["path"], f) for x in changes for f in (x.get("line") or [x.get("field")])}
    lines = [{f: None if f in hangs_on(still.get(line["path"])) and (line["path"], f) not in given else v for f, v in line.items()} for line in lines]
    lines = [{**line, "errors": {"read": "a fault"}, "content": None} if line["path"] in forced else line for line in lines]
    return [first, *lines], values_of(expect.get("right", []) + changes), faults, forced

def still_failing(entries):
    """{path: its errors} of the objects that `lenient` gives an error: they fail for a lenient reader too."""
    errors = {}
    for x in (x for e in entries for x in e.get("lenient", [])):
        if x.get("field") == "errors" or "errors" in x.get("line", {}):
            errors[x["path"]] = x["value"] if "field" in x else x["line"]["errors"]
    return {path: value for path, value in errors.items() if fails({"errors": value})}

def hangs_on(errors):
    """The fields that an object with these errors does not have."""
    return {f for operation in failed({"errors": errors}) for f in (["xattrs"] if "xattr" in operation else ["content", "target"])}

def faults_of(entry, listing, entries):
    """Where a strict reader gives an error for an entry: what fails in the listing at its paths, without what another entry is closer to; else the path itself."""
    if "boot" in entry:
        return set()                                          # a fault of the boot catalog, at no object
    near = lambda e, path: max((len(p) for p in e.get("paths", []) if covers(p, path)), default=0)
    rest = [e for e in entries if e is not entry and e["result"] == "error-on-access"]
    bad = [line["path"] for line in listing[1:] if fails(line)]
    bad = [p for p in bad if near(entry, p) >= max((near(e, p) for e in rest), default=0)]
    found = set()
    for path in entry.get("paths", ["/"]):
        if path != "volume":
            found |= {p for p in bad if covers(path, p)} or ({path} if "paths" in entry else set())
    return found

def of_volume(entry):
    """The fields of the volume that only a lenient reader gives, for an entry with the path `volume`."""
    return [x["field"] for x in entry.get("lenient", []) if "volume" in entry.get("paths", []) and x["path"] == "volume"]

def reports(entry, listing, mine, entries):
    """Whether the reader reports the entry's fault: at one of the objects, or for a folder above. For fields of the volume: it gives none of them.
    Where a lenient reader has the same errors: it gives no value that only the lenient answer has."""
    faults, fields = faults_of(entry, listing, entries), of_volume(entry)
    if fields and not faults:
        return all(by_path(mine[:1])["volume"][0].get(f) is None for f in fields)
    still = still_failing([entry])
    if faults and faults <= still.keys():
        right, got = by_path(listing), by_path(mine)
        only = [(x["path"], f) for x in entry["lenient"] for f, v in x.get("line", {x.get("field"): x.get("value")}).items() if f != "errors" and v is not None]
        return not any(g.get(f) is not None and not any(r.get(f) is not None and equal(r[f], g[f], f == "content") for r in right.get(path, []))
                       for path, f in only for g in got.get(path, []))
    faults = faults - still.keys()
    return any(line["path"] in faults and fails(line) or line["path"] not in still and above(line["path"], [line], faults) for line in mine[1:])

def above(path, lines, faults):
    """Whether the reader could not list this folder, and the damaged part is below it."""
    return any(shut(line) for line in lines) and any(path != p and covers(path, p) for p in faults)

def left_out(expect, path, field, line):
    """Whether `not_compared` has this field: everywhere, or for this object."""
    kind = (line or {}).get("type")
    for x in expect.get("not_compared", []):
        if x == field:
            return True
        if isinstance(x, dict) and x["field"] == field and x.get("type", kind) == kind:
            at = x.get("path")
            if at is None:
                meant = path != "volume"
            elif x.get("below"):
                meant = path not in ("volume", at) and covers(at, path)
            else:
                meant = path == at and x.get("nth", place(line)) == place(line)
            if meant:
                return True
    return False

def any_name(expect, listing, mine):
    """The reader's objects, those with the field `name` in `not_compared` under the listing's path, whatever name the reader has in that folder. Several in
    one folder are paired so that the fewest differences are left. A row with `below` is about all names below its folder."""
    rows = [x for x in expect.get("not_compared", []) if isinstance(x, dict) and x["field"] == "name"]
    for x in sorted((x for x in rows if x.get("below")), key=lambda x: len(x["path"])):
        mine = any_tree(expect, x["path"], listing, mine)
    unnamed = {x["path"] for x in rows if not x.get("below")}
    folder_of = lambda path: path.rsplit("/", 1)[0]
    for folder in sorted({folder_of(p) for p in unnamed}, key=len):
        paths = sorted(p for p in unnamed if folder_of(p) == folder and p in listing and p not in mine)
        others = [p for p in mine if p not in ("volume", "/") and folder_of(p) == folder and p not in listing]
        others += [None] * (len(paths) - len(others))
        if paths:
            far = lambda pairs: sum(1 if o is None else len(list(differences([], p, listing[p][0], mine[o][0], {}))) for p, o in pairs)
            ways = [tuple(zip(paths, way)) for way in (itertools.permutations(others, len(paths)) if len(others) <= 6 else [others])]
            new = {o: p for p, o in min(ways, key=far) if o is not None}
            mine = {next((n + path[len(o):] for o, n in new.items() if covers(o, path)), path): lines for path, lines in mine.items()}
    return mine

def any_tree(expect, top, listing, mine):
    """The reader's objects, those below the folder `top` under the listing's paths: the same tree, whatever the names. In each folder an object is
    paired by its name, else with one that has the same tree below it, else with an equal one, else with the one that differs least."""
    want, got = ({p: lines[0] for p, lines in side.items() if p not in ("volume", top) and covers(top, p)} for side in (listing, mine))
    known = [*want.values(), *got.values()]
    said_by_all = set.intersection(*map(set, known)) - {"path", "nth", "errors"} if known else set()
    keys = [k for k in sorted(said_by_all) if all(isinstance(line[k], (str, int)) for line in known)
            and not any(left_out(expect, p, k, line) for p, line in want.items())]

    def digests(side):
        """{path: digest of the object}, {path: digest of it and all below}, {folder: the paths in it}."""
        own, tree, inside = {p: json.dumps([line[k] for k in keys]) for p, line in side.items()}, {}, collections.defaultdict(list)
        for p in sorted(side, key=lambda p: (-p.count("/"), p)):
            tree[p] = hashlib.sha256(json.dumps([own[p], sorted(tree[c] for c in inside[p])]).encode()).hexdigest()
            inside[p.rsplit("/", 1)[0] or "/"].append(p)
        return own, tree, inside

    (want_own, want_tree, want_in), (got_own, got_tree, got_in) = digests(want), digests(got)
    out, todo = {p: lines for p, lines in mine.items() if p not in got}, [(top, top)]
    while todo:
        folder, other = todo.pop()
        left = {p.rsplit("/", 1)[1]: p for p in sorted(want_in[folder])}
        right = {p.rsplit("/", 1)[1]: p for p in sorted(got_in[other])}
        pairs = [(left.pop(name), right.pop(name)) for name in sorted(left.keys() & right.keys())]
        for want_key, got_key in ((want_tree, got_tree), (want_own, got_own), ({}, {})):
            alike = collections.defaultdict(list)
            for q in right.values():
                alike[got_key.get(q)].append(q)
            for name, p in list(left.items()):
                far = lambda q: sum(not left_out(expect, p, k, want[p]) for k, _ in differences([], p, want[p], got[q], {}))
                best, least = None, None
                for q in alike[want_key.get(p)][:200]:     # of so many equal ones the first is as good
                    n = far(q)
                    if least is None or n < least:
                        best, least = q, n
                    if not n:
                        break
                if best and not (least and want_key is want_tree):
                    alike[want_key.get(p)].remove(best)
                    del left[name], right[best.rsplit("/", 1)[1]]
                    pairs.append((p, best))
        pairs += [(folder.rstrip("/") + "/" + name, q) for name, q in right.items()]
        out.update((p, mine[q]) for p, q in pairs)
        todo += pairs
    seen = {id(lines) for lines in out.values()}
    return {**out, **{p: lines for p, lines in mine.items() if id(lines) not in seen}}     # what is in a folder that the reader does not list

def place(line):
    """Which of its path's lines this is, from 1."""
    return (line or {}).get("nth", 1)

def about(x):
    """Which line an object of `right` is about. None: each of its path."""
    return x.get("nth", 1 if "line" in x else None)

def values_of(changes):
    """{(path, which line): {field: value}} of what these objects of `right` or `lenient` say. `null` in a `line` says nothing, as in the listing."""
    fixed = {}
    for x in changes:
        said = {x["field"]: x["value"]} if "field" in x else {f: v for f, v in x.get("line", {}).items() if v is not None}
        fixed.setdefault((x["path"], about(x)), {}).update(said)
    return fixed

def corrected(expect, listing):
    """The listing with the corrections of `right`. Nothing is listed of a volume that has to be refused, or that only Linux refuses."""
    listing = listing if expect["open"] == "ok" else [{"volume": {}}]
    return applied(expect.get("right", []), listing)

def applied(changes, listing):
    """The listing with these changes."""
    first, *lines = listing
    seen = collections.Counter()
    for n, line in enumerate(lines):
        seen[line["path"]] = line.get("nth", seen[line["path"]] + 1)
        if seen[line["path"]] > 1:
            lines[n] = {**line, "nth": seen[line["path"]]}
    for x in changes:
        meant = [n for n, line in enumerate(lines) if line["path"] == x["path"] and about(x) in (None, place(line))]
        if "line" in x:
            known = lines[meant[0]] if meant else {"path": x["path"], **({"nth": about(x)} if about(x) > 1 else {})}     # by another line of the list
            lines = [*(line for n, line in enumerate(lines) if n not in meant), {**known, **x["line"]}]
        elif "optional" in x:
            continue                                          # it stays in the listing; check() knows that it may be missing
        elif "absent" in x:
            lines = [line for n, line in enumerate(lines) if n not in meant]
        elif x["path"] == "volume":
            key = "disk" if first.get("disk") else "volume"
            first = {**first, key: {**first[key], x["field"]: x["value"]}}
        else:
            lines = [{**line, x["field"]: x["value"]} if n in meant else line for n, line in enumerate(lines)]
    return [first, *lines]

def by_path(lines):
    """{path: its lines}. The first line is the volume."""
    first = lines[0]
    objects = {"volume": [first.get("volume") or first.get("disk") or first]}
    for line in lines[1:]:
        objects.setdefault(line["path"], []).append(line)
    return objects

def covers(path, other):
    """Whether `other` is `path` or below it."""
    return path == "/" or other == path or other.startswith(path + "/")

def owners(entries, path):
    """The ids of the cases to name: the entries with the longest path that covers this one, else those of the whole volume."""
    longest = {e["id"]: max((len(p) for p in e.get("paths", []) if covers(p, path)), default=0) for e in entries}
    most = max(longest.values(), default=0)
    return [i for i, n in longest.items() if n == most] if most else [e["id"] for e in entries if "volume" in e]

def is_limit(operation, error):
    return "xattr" in operation and error in ("E2BIG", "ERANGE")

def failed(line):
    """The operations that gave an error for the object. `getxattr:user.a` names the attribute."""
    errors = [(operation.split(":")[0], error) for operation, error in (line.get("errors") or {}).items()]
    return [o for o, error in errors if o in OPERATIONS and error not in ("ENOTSUP", "EOPNOTSUPP") and not is_limit(o, error)]

def fails(line):
    """Whether the object gives an error."""
    return bool(failed(line)) or ("lvm:lv_active" in line and line["lvm:lv_active"] is None and line.get("content") is None
            and not line.get("lvm:lv_skip_activation") and "public" in (line.get("lvm:lv_role") or []))

def shut(line):
    """Whether a folder could not be opened or listed. One of which only an attribute failed still has to show its content."""
    return any("xattr" not in operation for operation in failed(line))

def may_fail(line):
    """Whether Linux did not say that the object can be read: it met a limit of its system call, or did not read the content."""
    limit = any(is_limit(operation, error) for operation, error in (line.get("errors") or {}).items())
    return limit, line.get("type") in ("file", "blockdev") and "content" in line and line["content"] is None

def has_to_fail(entries, path, line):
    """Whether a right reader gives an error for the object: Linux did, or an entry says so where Linux met a limit or did not read."""
    return fails(line) or any(may_fail(line)) and is_named(entries, path)

def is_named(entries, path):
    return any(e["result"] == "error-on-access" and any(covers(p, path) for p in e.get("paths", [])) for e in entries)

def to_compare(entries, forced, still, listing, mine):
    """Each (path, the listing's lines, the reader's lines), without what is below a folder that gives an error. An object that is not in the listing is
    left out only where Linux could not list the folder: then nobody knows. still: where `lenient` has the error, and says what is there."""
    unknown = [path for path, lines in listing.items() if path not in forced and path not in still and any(shut(line) for line in lines)]
    closed = [path for path, lines in listing.items() if path not in still and any(shut(line) for line in lines)]
    closed += [path for path, lines in mine.items() if any(shut(line) for line in lines)     # the reader's own error, which is a difference
               and not any(has_to_fail(entries, path, line) for line in listing.get(path, []))]
    for path in sorted({*listing, *mine}):
        right, got = listing.get(path, []), mine.get(path, [])
        if right and got or not any(path != folder and covers(folder, path) for folder in (closed if right else unknown)):
            yield path, right, got

def pairings(right, got):
    """The ways to pair the lines of one path, those in order first; None where one side has no more. Of more than six lines only that way."""
    most = max(len(right), len(got))
    right, got = ([*lines, *[None] * (most - len(lines))] for lines in (right, got))
    return (zip(way, got) for way in (itertools.permutations(right) if most <= 6 else [right]))

def differences(entries, path, r, g, said):
    """Each (field, what) of two lines. The field is None where there is only one of them. said: the values that `right` gives the line."""
    if r is None or g is None:
        yield None, "there 0 times, and has to be" if r else "there, and has not to be"
        return
    must, unread = has_to_fail(entries, path, r), may_fail(r)[1]
    if fails(g) != must and (must or not unread):
        yield "errors", "no error, and has to give one" if must else "an error, and has to be read"
    for field in (r.keys() & g.keys()) - {"errors", "path", "nth", "content_prefix"}:
        if field in said and said[field] is None:
            if g[field] is not None:
                yield field, f"{field} is {g[field]!r:.80}, and the disk has none"
            continue
        if r[field] is None or g[field] is None and fails(g):
            continue                                       # Linux did not say it, or the reader's error is the difference
        if field == "type" and "lstat" in (r.get("errors") or {}):
            continue                                       # `other`: Linux could not say what it is
        if not equal(r[field], g[field], field == "content"):
            yield field, f"{field} is {g[field]!r:.80}, and has to be {r[field]!r:.80}"

def equal(right, got, part=False):
    """`null` in the listing is not compared. part: the reader may leave keys out (`holes` and `ranges` of the content)."""
    if isinstance(right, dict) and isinstance(got, dict):
        return (part or right.keys() == got.keys()) and all(equal(right[k], got[k]) for k in right.keys() & got.keys())
    return right is None or right == got

def content_sha256(read, size, content):
    """The `sha256` that the listing's `content` has to have. read(offset, length) gives your reader's bytes of the object."""
    left_out = [*(content.get("holes") or []), *([r["offset"], r["length"]] for r in content.get("ranges") or [] if r["kind"] == "undefined")]
    digest, at = hashlib.sha256(), 0
    for offset, length in [*sorted(left_out), [size, 0]]:
        while at < offset:
            data = read(at, min(offset - at, 1 << 20))
            if not data:
                return "the content ends early"
            digest.update(data)
            at += len(data)
        at = max(at, offset + length)
    return digest.hexdigest()
```

Give your reader a time limit too: some broken disks lead a careless one round in a circle.

## What is compared

Every object of the listing, and that there is no other. Of each object, the fields that both sides have, so leave out what your reader does not have. Keys with a
colon (`xfs:fiemap`) are the format's own; most readers have few of them. A field that is `null` in the listing is not compared: Linux did not say it. One that `right` sets to `null` is.
Below a folder that gives an error, in the listing or in your reader, nothing is compared: the folder's own difference is the result. `lenient` has a `line` for each object
of a folder that a lenient reader can list.

**`content`.** `content.sha256` is not the hash of the whole file. It is the SHA-256 of the bytes outside the listing's `holes` (`[offset, length]`), in
order, and without `ranges` of the kind `undefined`. `content_sha256` above does it; put its result in your object as `"content": {"sha256": ...}`. For a file with
neither, it is the hash of the file. Then look at the holes: your reader has to give zeros there, which the hash does not say. An extent that is allocated and was
never written is a hole too. Give your own `holes` only when your reader reports them; an undefined range may hold anything.

**`content_prefix`.** A file that Linux refused has no `content`; `content_prefix` says how many bytes (`bytes`) it read from the start before that, and their
`sha256` (of the bytes outside its `holes`). It is information and is not compared.

**When the listing has `errors`.** An object fails when an operation in `errors` failed: `lstat`, `open`, `read`, `seek`, `readdir`, `readlink`, `getxattr` or `listxattr`.
Your reader then has to fail for that object, at whatever operation and with whatever error. The fields that the listing still has are compared; those it lost are
`null`. What lies below a folder is not compared when Linux could not open or list the folder. When only an attribute of the folder failed, your reader has to
show the content. Only the `type` is `other` when `lstat` failed, which says nothing. These are no failures: names that end in an ioctl's (`FS_IOC_FIEMAP`), and `ENOTSUP`. `E2BIG` or
`ERANGE` of an attribute are limits of the system call, and a failure only when an entry with the result `error-on-access` has a path that covers the object.

A logical volume (LVM2) that Linux shows and could not activate counts as failed: role `public`, `lvm:lv_active` null, no `content`, and `lvm:lv_skip_activation` null.

**A file or volume without `content` and without an error** is one that Linux did not read (a snapshot that is not activated by default, a volume too
large). It may read or fail, unless an entry with `error-on-access` covers it: then it has to fail.

**Several lines with one path.** A broken folder can have a name twice. Give each entry its own line, with what that
entry points to. Your order does not matter: the code pairs the lines so that the fewest differences are left. In `right`, `lenient` and `not_compared`, `nth` is the line's place among those of its path in
the listing, from 1. Lines that `right` adds count on from there, and one that it removes keeps its number. `corrected` writes the place into the lines after the first.

**When nothing opens.** An error, or for LVM2 no groups, in bounded time. Where Linux itself crashes or hangs the block says `refuses` all the same: do not copy that.

**Partition tables.** The answer is the list of partitions, not a file tree. The first line has the disk: the kind of table, its ID and `sector_size`.
Each other line is one partition: `path` is `/` and its number, `"type": "file"`, `size` its length in bytes, `content` the hash of its bytes, `partitions:start`
its first byte on the disk, and `partitions:type`, ID, name and flags as `partitions:` fields where the table has them. The extended partition of an MBR is no
line, and neither is the entry of type 0xEE in an MBR or an unused slot of an Apple map (length 0): drop them from your reader's list before comparing. `partitions:flags` is the boot byte of an MBR, the
attributes of a GPT and, only where `right` has it, the status word of an Apple map. The content of a partition too large to read is `null`.
Linux read these disks with `gpt` on its command line, so that it takes a backup GPT, and one without a protective MBR.

- Tell your reader which table to read. Another table on the disk counts only where the definition of the named one mentions it. Without a protective MBR a
  strict reader finds no GPT, and a lenient one lists it.
- A GPT with a damaged primary header or table and a sound backup lists the backup's partitions.
- Partitions that overlap or end past the disk's end, and a chain of logical partitions that is broken: a strict reader gives an error or refuses the table;
  a lenient one lists what is written, of a broken chain what comes before the break. A partition that only some right readers list is `optional`. Bytes past the end of the disk are not compared. A reader that cuts,
  drops or repeats a partition without saying so, or that does not end, is wrong.

**When a test fails**, the message has the fixture, the case and the mistake that the disk was built to show. The readme says more, and
`catalog/<format>/` has the case's record under its ID.
