#!/usr/bin/env python3
"""What a volume held before its damage, for what the view from before a repair cannot show: all of a volume that the reader refuses, or the
objects and values that it refuses in one that it opens (record-format section 7: the view before is then that of the field edit's base).
observe.py uses it for the checker word. What the reader does show before the repair is compared with that alone (partly): a value that the
edit changed and the checker left is no loss of the checker's.

The reference is one of these, the first that there is:
  1. the disks before the edits at the end of the build log (Format.EDIT_TOOLS), opened by the same reader with the same options:
     kept      a copy of the shared base's own disks (build.py), when the edits are all that follows it: every value is compared
     rebuilt   the log replayed up to the edits: a few values differ in any second build (REBUILT), and are compared as far as they can be
  2. what the build's steps wrote (contents.py): objects at their places, sizes, bytes, link targets; no metadata. For an image that no edit
     damaged (an old writer's), or whose base the reader refuses too
Of a refused volume everything is compared, not only a case's folder: which objects a repair touches is not known before.
Python 3.9+, standard library only."""
import calendar
import json
import os
import re
import shutil
import sys
import time
from pathlib import Path, PurePosixPath

sys.path.insert(0, str(Path(__file__).resolve().parent))
import contents  # noqa: E402
import envlib as el  # noqa: E402
import formats  # noqa: E402
sys.path.insert(0, str(el.COMMON))
import fixturelib as fl  # noqa: E402
import replay as rp  # noqa: E402

TIMES = ("mtime", "atime", "ctime", "btime")
CLOCK_SLACK = 5   # seconds that the VM's clock and the host's may be apart
# what a second build of the same log gives other values for, so that a difference from a rebuilt base says nothing of the repair
REBUILT = {
    "generation": "the driver draws a random number for each new inode",
    "fiemap": "the allocator may choose other blocks: the start on the disk is left out, the logical ranges, lengths and flags are compared",
    "fiemap_xattr": "as fiemap",
    "fibmap": "as fiemap, a list of block numbers",
    "ea_block": "as fiemap, the block of the extended attributes",
}
# of the volume record every value is compared, but these and the format's own Format.VOLUME_RECOUNTED: each repair may give another one, which loses nothing
FREE_COUNTS = ("statfs_bfree", "statfs_bavail", "statfs_ffree", "space")


def edits_from(steps, tools):
    """The number of the first of the edits that end the recipe (replay.recipe), len(steps) when its last step is none."""
    n = len(steps)
    while n and steps[n - 1][0] == "host":
        argv = [str(a) for a in steps[n - 1][1]["argv"]]
        argv = argv[formats.program(argv):]
        script = len(argv) > 1 and re.fullmatch(r"python3?(\.\d+)?", Path(argv[0]).name)
        if not re.fullmatch(tools, Path(argv[1] if script else argv[0]).name):
            break
        n -= 1
    return n


def drop_missing(build, image, wdir):
    """Remove the rebuilt disks that the fixture leaves out: what is beside the image is attached."""
    for n in fl.missing_devices(build):
        (wdir / image.replace("-img0.", f"-img{n}.")).unlink(missing_ok=True)


def base_disks(build, wdir):
    """(the first disk of the volume before its edits, in the empty folder `wdir`, whether it is the kept original), or None when the log does not
    end with edits. el.Fatal when it cannot be made again."""
    build = {**build, "log": [{**e, "argv": fl.entry_argv(e)} if e.get("argv_raw") else e for e in build["log"]]}
    try:
        image, steps = rp.recipe(build)
        cut = edits_from(steps, el.FMT.EDIT_TOOLS)
        if cut in (0, len(steps)):
            return None
        done, _ = rp.base_steps(build, steps)
        if done == cut and kept_base(build, wdir):
            drop_missing(build, image, wdir)
            return wdir / image, True
        server = os.environ.pop("CORPUS_VM_SERVER", None)   # a build's boots are their own, and take as long as they need
        try:
            rp.rebuild(build, wdir, steps, cut)
        finally:
            if server:
                os.environ["CORPUS_VM_SERVER"] = server
    except (rp.Fatal, OSError) as e:
        raise el.Fatal(f"the volume before its edits cannot be built again: {e}")
    drop_missing(build, image, wdir)
    return wdir / image, False


def unbroken_disk(build, wdir, count):
    """The disk of the volume before the last `count` steps of the build log, a design's break (`"break_steps"`), made in the empty folder `wdir`."""
    build = {**build, "log": [{**e, "argv": fl.entry_argv(e)} if e.get("argv_raw") else e for e in build["log"]]}
    server = os.environ.pop("CORPUS_VM_SERVER", None)   # a build's boots are their own
    try:
        image, steps = rp.recipe(build)
        if type(count) is not int or not 0 < count <= len(steps) - edits_from(steps, el.FMT.EDIT_TOOLS):
            raise el.Fatal(f'"break_steps": the build log does not end with {count!r} edits')
        rp.rebuild(build, wdir, steps, len(steps) - count)
    except (rp.Fatal, OSError) as e:
        raise el.Fatal(f"the volume before the break cannot be built again: {e}")
    finally:
        if server:
            os.environ["CORPUS_VM_SERVER"] = server
    drop_missing(build, image, wdir)
    return wdir / image


def kept_base(build, wdir):
    """Copy the shared base's own disks to `wdir`, under the names that the log has for them; False when they are gone, or were built again since (other time stamps)."""
    key = fl.base_note(build)[0]
    name = f"{el.FS}-base-{key[:12]}"
    folder = el.bases_root() / el.FS / key
    if not (folder / "build.json").is_file():
        return False
    log = json.loads((folder / "build.json").read_text(encoding="utf-8"))["log"]
    if [e.get("timestamp") for e in log] != [e.get("timestamp") for e in build["log"][:len(log)]]:
        return False
    for p in (folder / name).glob(f"{name}-img*.dd"):
        el.copy_sparse(p, wdir / p.name.replace(name, fl.log_slug(build)))
    return True


def seconds(text):
    """A view's or a log's time in seconds since 1970, None for no time."""
    m = re.fullmatch(r"(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)(?:\.(\d+))?Z", str(text))
    return None if not m else calendar.timegm(time.strptime(m[1], "%Y-%m-%dT%H:%M:%S")) + float(f"0.{m[2] or 0}")


def build_window(build):
    """(first, last) second of the build log, with the clocks' slack."""
    at = [t for e in build["log"] for k in ("timestamp", "ended") if (t := seconds(e.get(k))) is not None]
    return min(at) - CLOCK_SLACK, max(at) + CLOCK_SLACK


def same_value(key, old, new, window):
    """Whether the repaired copy's value `new` is the reference's; `window`: the reference is rebuilt, and the original build ran then."""
    if key == "content" and old and new:   # its hash and holes: `ranges` is what the log says of the same bytes
        old, new = ({k: v for k, v in x.items() if k != "ranges"} for x in (old, new))
    if old == new:
        return True
    if window is None:
        return False
    if key in TIMES:   # set while it was built: some second of its own build in either
        a, b = seconds(old), seconds(new)
        return a is not None and b is not None and window[0] <= b <= window[1] and a >= window[0]
    name = key.split(":")[-1]
    if name in ("fiemap", "fiemap_xattr"):
        there = lambda es: [{k: v for k, v in e.items() if k != "physical"} for e in es or []]  # noqa: E731
        return there(old) == there(new)
    if name == "fibmap" and isinstance(old, list) and isinstance(new, list):
        return len(old) == len(new)
    return name in REBUILT and (old is None) == (new is None)


def counts_corrected(before, after):
    """The paths of view `after` whose link count is a true one that the repair wrote: the number of the names that exist (of a folder its own, its `.` and
    its folders' `..`), no name fewer than in `before` (the view lines from before the repair, and the reference's). Counting names again is no loss
    (record-format section 7). Without object numbers in the view nobody can tell."""
    def names(lines):
        """{object number: its names}, {folder's path: its folders}, of view lines."""
        of, below = {}, {}
        for p, x in {x["path"]: x for x in lines}.items():
            if x.get("object") is not None:
                of.setdefault(x["object"], set()).add(p)
            if x.get("type") == "dir" and p != "/":
                below.setdefault(p.rpartition("/")[0] or "/", set()).add(p)
        return of, below
    (old, old_dirs), (new, new_dirs) = names(before), names(after)
    out = set()
    for x in after:
        p, n = x["path"], x.get("object")
        if n is None or x.get("nlink") is None:
            continue
        had, has = (old_dirs.get(p, set()), new_dirs.get(p, set())) if x.get("type") == "dir" else (old.get(n, set()), new[n])
        if had <= has and x["nlink"] == len(has) + (2 if x.get("type") == "dir" else 0):
            out.add(p)
    return out


def types_corrected(before, after):
    """The view lines `before` without the `entry_type` that the repair set to the inode's type (view `after`): a folder's entry that says what the inode
    says loses nothing."""
    right = {x["path"] for x in after if "entry_type" not in x}
    return [{k: v for k, v in x.items() if k != "entry_type"} if "entry_type" in x and x["path"] in right else x for x in before]


def lacks(base, base_volume, after, after_volume, window=None):
    """(what the repaired copy lacks, what it has that the reference has not), one text each. base, after: view lines; the volumes: their
    records; window (build_window) when the reference is rebuilt."""
    old, new = ({x["path"]: x for x in ls} for ls in (types_corrected(base, after), after))
    out, counted = [], counts_corrected(base, after)
    added = sorted(set(new) - set(old))
    for p, x in sorted(old.items()):
        if p not in new:
            out.append(moved_or_gone(p, x.get("object"), x["type"], new, old))
            continue
        keys = [k for k in sorted({*x, *new[p]}) if not same_value(k, x.get(k), new[p].get(k), window) and not (k == "nlink" and p in counted)]
        if keys:
            out.append(f"{p}: other {', '.join(keys)}")
    return out + volume_lacks(base_volume, after_volume), [f"{p}: new" for p in added] + volume_added(base_volume, after_volume)


def recounted(*volumes):
    """{key: [(part, item)]} of the format's VOLUME_RECOUNTED, (None, None) for a whole key. el.Fatal for a path that neither the volume records nor the
    format's REGISTRY know: a typing mistake would leave a value compared, or its report unread."""
    out = {}
    for path in el.FMT.VOLUME_RECOUNTED:
        m = re.fullmatch(r"([^:.]+:[^:.]+)(?:\.([^:.]+)(?::([^:.]+))?)?", path)
        key, part, item = m.groups() if m else (path, None, None)
        values = [v[key] for v in volumes if key in v]
        parts = [v[part] for v in values if isinstance(v, dict) and part in v]
        said = " ".join(str(x) for x in el.FMT.REGISTRY.get(key) or ())
        names = lambda word: re.search(rf"(?<!\w){re.escape(word)}(?!\w)", said)  # noqa: E731
        if not m or not (values or said) or part and not (parts or names(part)) or item and not (any(isinstance(x, list) and item in x for x in parts) or names(item)):
            raise el.Fatal(f"VOLUME_RECOUNTED: {path!r} is in no volume record and not in the plug-in's REGISTRY (a flag that no volume here has: name it in the key's row)")
        out.setdefault(key, []).append((part, item))
    return out


def counting(key, value, exempt):
    """What counts of a value of the volume record: None when a repair may change all of it by nature (FREE_COUNTS, a whole key of `exempt`, the engine's own
    `state`), else the value without the parts and list items that `exempt` (recounted) names."""
    paths = exempt.get(key, [])
    if key == "state" or key.split(":")[-1] in FREE_COUNTS or (None, None) in paths:
        return None
    if isinstance(value, dict):
        value = {k: [x for x in v if (k, x) not in paths] if isinstance(v, list) else v for k, v in value.items() if (k, None) not in paths}
    return value


def change(old, new):
    """The difference of two values of a record as a short text: of lists what went and came, of objects the keys that differ."""
    if isinstance(old, dict) and isinstance(new, dict):
        return ", ".join(f"{k} {change(old.get(k), new.get(k))}" for k in sorted({*old, *new}) if old.get(k) != new.get(k))
    if isinstance(old, list) and isinstance(new, list):
        out = [f"{sign}{x}" for sign, a, b in (("-", old, new), ("+", new, old)) for x in a if x not in b]
        return " ".join(out) or "in another order"
    return " -> ".join(json.dumps(x, ensure_ascii=False) for x in (old, new))


def opened_as(volume, other):
    """The volume record `volume` of a view whose options let the driver replay a log, for a comparison with one opened without a replay: with the mount
    options of `other`, the same volume opened that way too, or with none when it did not open. statfs's flags say the options again."""
    of_mount = lambda k: ":mount_options" in k or k.endswith(":statfs_flags")  # noqa: E731
    out = {k: v for k, v in volume.items() if not of_mount(k)}
    return {**out, **{k: v for k, v in (other or {}).items() if of_mount(k)}}


def volume_changes(old, new):
    """{key: (value before the repair, value after it)} of the volume record where they differ and that counts (counting).
    Mount options that only one of them has are not compared: the two volumes were opened in different ways (opened_as)."""
    keys = [k for k in {*old, *new} if not k.endswith(":mount_options_raw") and not (k.endswith(":mount_options") and None in (old.get(k), new.get(k)))]
    exempt = recounted(old, new)
    both = {k: [counting(k, x.get(k), exempt) for x in (old, new)] for k in sorted(keys)}
    return {k: (a, b) for k, (a, b) in both.items() if a != b}


def undamaged_value(key, ref, new):
    """The undamaged volume's value of a key that the reader gave none of before the repair, None without a reference (`ref`: its volume record)."""
    return counting(key, ref.get(key), recounted(ref, new)) if ref else None


def volume_lacks(old, new, ref=None):
    """What the volume record says otherwise after the repair, one text for each key: a label, a UUID, a value of the format's that a user sees.
    A value where there was none is a loss only when the undamaged volume (`ref`: its record, or None) has another."""
    out = []
    for k, (a, b) in volume_changes(old, new).items():
        r = undamaged_value(k, ref, new) if a is None else None
        if a is not None or r not in (None, b):
            out.append(f"the volume: other {k} ({change(a, b)}{'' if r is None else f', undamaged {json.dumps(r, ensure_ascii=False)}'})"[:300])
    return out


def volume_added(old, new, ref=None):
    """The values of the volume record that the repair brought where there was none, and that are no loss (volume_lacks)."""
    return [f"the volume: new {k} ({change(a, b)}{'' if undamaged_value(k, ref, new) is None else ', as undamaged'})"[:300]
            for k, (a, b) in volume_changes(old, new).items() if a is None and undamaged_value(k, ref, new) in (None, b)]


def volume_differs(old, new):
    """The keys of the volume record that differ and change no word (counting)."""
    exempt = recounted(old, new)
    return sorted(k for k in {*old, *new} if old.get(k) != new.get(k) and counting(k, old.get(k), exempt) == counting(k, new.get(k), exempt))


def written(want, folders, links):
    """{path: type} of the objects that the build's steps made."""
    return {**{p: "dir" for p in folders if p != "/"}, **{p: "symlink" for p in links}, **{p: "file" for p, x in want.items() if x}}


def moved_or_gone(path, number, kind, after, known):
    """What became of an object that is not at its `path` after the repair; known: the paths that were there before."""
    same = [p for p, x in after.items() if number is not None and p not in known and x.get("object") == number and kind in (None, x["type"])]
    return f"{path}: moved to {same[0]}" if same else f"{path}: gone"


def unreadable(lines):
    """Whether the reader refused a part of what the view lines are about."""
    return any(x.get("errors") for x in lines)


def edited(build, tools):
    """Whether the log has an edit of the image anywhere: else the volume is as its writer left it, and what the reader refuses in it is no damage."""
    try:
        return any(kind == "host" and edits_from([(kind, e)], tools) == 0 for kind, e in rp.recipe(build)[1])
    except rp.Fatal:   # a log that nobody can read again: nothing says that it has none
        return True


def partly(old, new, after, base=None, window=None, steps=None, sound=False, counted=(), held=()):
    """(what the repaired volume lacks, why it cannot be told or None, new objects that are no loss) for view lines `old` of which the reader refused a part (`errors`). new: the
    same objects' lines after the repair; after: the whole view after it; base: the undamaged volume's view lines, or None; window: as in
    lacks; steps: lacks_steps's first four arguments, or None. A value that `old` has must be the same in `new`; one that the reader refused must be the
    reference's, and so must the objects of a folder that it refused to list. A value that the reader refuses in the reference too is none, and so is one of a `sound`
    volume (not `edited`) that it refuses after the repair as before. An attribute that the reference has not is the edit's: it must be there still. counted: counts_corrected's paths. held:
    the paths that the dump of the damaged image lists (Format.dump_paths): in a folder that the reader refused, one of them is no loss when the repair shows it."""
    before, there, ref = ({x["path"]: x for x in ls} for ls in (old, after, base or []))
    want, folders, links, unclear = steps or ({}, (), {}, ())
    wrote = written(want, folders, links) if base is None else {}
    shut = tuple(p.rstrip("/") + "/" for p, x in before.items() if {"readdir", "lstat"} & set(x.get("errors") or {}))
    out, why = [], None
    hidden = {p for p in {*ref, *wrote} if p not in before and p.startswith(shut)} if shut else set()
    for p in sorted({*before, *hidden}):
        x, n, r = before.get(p, {}), there.get(p), ref.get(p)
        errors = x.get("errors") or {}
        blind = p in hidden or "lstat" in errors
        if n is None:
            number = x.get("object") if x.get("object") is not None else (r or {}).get("object")
            out.append(moved_or_gone(p, number, (r or {}).get("type") or wrote.get(p) or (None if blind else x["type"]), there, {*before, *ref}))
            continue
        bad = []
        for k in sorted({*x, *n, *(r or {})} - {"path", "category"} - ({"errors"} if errors or blind else set())):
            a, b = None if blind else x.get(k), n.get(k)
            if k == "nlink" and p in counted:
                continue
            if k == "xattrs" and a and errors:   # a listed name whose value the reader refused
                known, now = (r or {}).get("xattrs") or {}, b or {}
                same = {name for name, v in a.items() if v is None and name not in known and (r or sound) and name in now and now[name] is None}
                a = {name: known.get(name, "?") if v is None and name not in same else v for name, v in a.items()}
                a = {name: "gone" if v == "?" and name not in now else v for name, v in a.items()}
                if "?" in a.values():
                    why = why or f"{p}: the reader refused an extended attribute before the repair, and nothing says what it held"
                    a = {name: (b or {}).get(name) if v == "?" else v for name, v in a.items()}
            if sound and a is None and b is None and errors.items() <= (n.get("errors") or {}).items():
                continue
            if a is not None or not (errors or blind):
                bad += [k] if a != b else []
            elif r is not None:
                bad += [k] if not same_value(k, r.get(k), b, window) and not (r.get(k) is None and r.get("errors")) else []
            elif k == "content" and (wrote.get(p) == "file" or b is not None or n["type"] == "file"):
                if p in want and want[p] and p not in unclear:
                    bad += [k] if n.get("size") != want[p]["size"] or "ranges" not in (b or {}) else []
                elif b is None:
                    bad.append(k)
                else:
                    why = why or f"{p}: nothing says what the file held"
            elif k == "type" and p in wrote and wrote[p] != b or k == "target" and p in links and links[p] != b:
                bad.append(k)
            elif k == "xattrs" and any(op.startswith(("listxattr", "getxattr")) for op in errors):
                why = why or f"{p}: the reader refused its extended attributes before the repair, and nothing says what they held"
        if bad:
            out.append(f"{p}: other {', '.join(bad)}")
    extra = [x["path"] for x in new if x["path"] not in before and x["path"] not in hidden
             and not any(p.startswith(x["path"] + "/") for p in before)]   # the case's own folder, its line when nothing is left in it
    was_there = [p for p in extra if p in held and p.startswith(shut)] if shut else []   # any other name may be the remains of a lost one
    extra = [p for p in extra if p not in was_there]
    untold = [p for p in extra if shut and base is None and p.startswith(shut)]   # it may have been there: nobody says
    out += [f"{p}: new" for p in extra if p not in untold]
    if untold or shut and base is None and not wrote:
        why = why or f"{(untold or shut)[0]}: the reader did not list its folder before the repair, and nothing says what that held"
    return out, None if out else why, [f"{p}: new, the dump of the damaged image lists it" for p in was_there]


def lacks_steps(want, folders, links, unclear, after):
    """(what the repaired copy lacks of what the build's steps wrote, new objects, why it cannot be told or None). want: contents.expected's files;
    folders; links: {path: target}; unclear: paths a command names that contents.py knows no operation of; after: view lines read with
    `want`, so a file with the right bytes has content.ranges."""
    new = {x["path"]: x for x in after}
    wrote = written(want, folders, links)
    if not wrote:
        return [], [], "no step names an object of the volume"
    out, why = [], None
    for p, kind in sorted(wrote.items()):
        x = new.get(p)
        if x is None:
            out.append(f"{p}: gone")
        elif kind == "symlink" and x.get("target") != links[p]:
            out.append(f"{p}: another target")
        elif kind == "file" and (x.get("size") != want[p]["size"] or "ranges" not in (x.get("content") or {})):
            if p in unclear:
                why = why or f"{p}: a command that contents.py does not know may have written it"
            else:
                out.append(f"{p}: other bytes or size")
        elif kind == "dir" and x["type"] != "dir":
            out.append(f"{p}: another type")
    # a file that no step is known to have made has no expected bytes: a view with one cannot be told right from wrong
    other = [p for p, x in new.items() if x["type"] == "file" and p not in wrote and not p.startswith("/lost+found/") and "ranges" not in (x.get("content") or {})]
    if other and not out and not why:
        why = f"{other[0]}: no step is known to have made it"
    above = {q.as_posix() for p in wrote for q in PurePosixPath(p).parents}
    return out, sorted(f"{p}: new" for p in new if p not in wrote and p not in above), None if out else why


def word(lost, why):
    """The checker word of a repair (the check's state is `fixed`)."""
    return "unobserved" if why else "fix-discards-data" if lost else "fix-no-loss"


def empty(folder):
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(parents=True)
    return folder
