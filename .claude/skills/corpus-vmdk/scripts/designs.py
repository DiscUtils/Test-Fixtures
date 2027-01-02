"""The designs of the set: what every fixture is made of and what its disk must hold. The designs themselves are in areas/<AREA>.py, one module for each area, loaded by name; an area
unit writes only its own. The expected content is what the steps write, never what a reader gave.

base(name, *steps)     the writer's steps, run in an empty folder (build.py):
  ("create", place, size, options, hint or None)   qemu-img create -f vmdk -o options [-b hint]; a size None takes the parent's
  ("write", place, runs)                           one qemu-io session that writes the runs in this order
  ("zero", place, [(offset, length), ...])         qemu-io write -z
  ("convert", place, size, options, runs)          a raw file with the runs, qemu-img convert -f raw -O vmdk -o options
  ("vmdk-convert", place, size, flags, runs[, test])   the same with vmdk-convert and a list of flags; test(image): run again, 50 times at most, until it is true
  ("text", place, text), ("copy", place, from), ("move", place, from)    a file written by hand, copied, renamed
  ("extend", place, length)                        the file grows to that length with a hole: the writer puts its next grain behind it
  a step that names a path below /srv runs in a mount namespace of its own, where /srv is this folder: so a full path is true while the disks are made
  a run is (offset, length, identity), bytes of the content generator for (seed = the base's name, identity, guest offset): stream 2, lines that compress; with a fourth value 1
  stream 1, which does not compress; or (offset, bytes).
fix(slug, cases, files, disk, check, mistakes=..., ...)     one fixture:
  files {place: role}    what is stored, the one to open first first; every file that the base made has to be named here or in `gone`
  disk                   Disk: what a right reader shows (put, hard, zero, err; skip where nothing has a right value); None: the right answer is to refuse, and there is no listing
  check(files)           asserts the form as it lies in the finished files, before anything is stored
  mistakes {case: "a|b,c"}   its wrong readers: switches of diskread.py or of reader_mistake(); `|` between readers, `,` between the switches of one
  base                   the base's name when it is not the slug
  edit(files)            for a byte edit: changes the files with forms.py and returns the list of its edits
  gone {place: role}     files that the writer made and that are left out of the image
  before                 Disk of a broken image without its edits: each wrong reader has to be right there
  Second right answers:
  refuses=True           with a disk: to refuse is the strict answer, the listing (errors included) the lenient one. So too where a record says "error-on-access, a reader may refuse"
  may_refuse="why"       the disk reads as listed, and a reader may refuse it
  lenient {offset: (length, Disk)}    parts of the disk that may read otherwise; lenient_by {case: switches} the reader that gives it
  choice [case]          a check whose mistake gives the lenient answer too, so that no image can tell them apart; mistakes.py then writes the kind `choice`, which proves nothing
  say {fails, still_reads, lenient, edit: words}    in place of the record's sentence; records.py already takes the example byte values out of it
  full (placeholder, place)   the disk names its parent by this full path alone (full_holder), and the parent's file has this place; the manifest gets `full_path`
  unread {case: words}   what the case is about and no outside reader shows; the readme and the case's rows of readers.tsv say so
  sector_open            no reader at hand tells the sector size: the listing and the readme leave it out
A case that is not in cases.jsonl (one that is held) is left out, and so is a fixture with no case left: the design stays here until the case is back.
also(slug, cases, check, mistakes)      more cases, of any area, that a topic fixture holds as it is
reader_mistake(name, Sparse=Mixin, Flat=Mixin, Disk=Mixin)     a wrong reader of the area's own, without a change to diskread.py"""
import importlib, importlib.util, json, sys, traceback
import diskread, place
import forms as f
from disk import Disk, M
K, G = 1 << 10, 1 << 30
SPARSE, STREAM = "subformat=monolithicSparse", "subformat=streamOptimized"
spec = importlib.util.spec_from_file_location("lay_out", place.ROOT / "tools/corpus/common/lay-out.py"); lay_out = importlib.util.module_from_spec(spec); spec.loader.exec_module(lay_out)
def full_holder(names): """(placeholder, place) of a parent"""; return lay_out.filled("/srv/corpus-full-path", names, 200, "ascii", "")[1], names
BASES, FIX, FAILED, MORE, NOW = {}, {}, {}, [], [None]


def base(name, *steps): assert name not in BASES, f"two bases {name}"; BASES[name] = steps
def fix(slug, cases, files, disk, check, mistakes, base=None, seed=None, **more):
    assert slug not in FIX, f"two designs {slug}"; seed = seed or base or slug
    x = {"cases": list(cases), "area": NOW[0], "base": base or slug, "files": files, "disk": disk, "checks": [check], "mistakes": mistakes, "edit": None, "gone": {}, "before": None, "refuses": disk is None, "may_refuse": None, "lenient": {}, "lenient_by": {}, "say": {}, "choice": (), "unread": {}, "full": None, "sector_open": False}
    assert more.keys() <= x.keys(), sorted(more.keys() - x.keys()); x.update(more); assert set(cases) == set(mistakes), f"{slug}: each case needs its mistake"
    assert not (x["refuses"] and (x["may_refuse"] or x["lenient"])), f"{slug}: `refuses` with a disk is the lenient answer already"
    for at, (n, d) in x["lenient"].items(): d.marks = disk.marks = (*disk.marks, at, at + n)
    for d in (disk, x["before"], *(d for _, d in x["lenient"].values())): d and d.done(seed)
    if disk: disk.sector_open = x["sector_open"]
    FIX[slug] = x
def also(slug, cases, check, mistakes): assert set(cases) == set(mistakes); MORE.append((NOW[0], slug, cases, check, mistakes))
def reader_mistake(name, **kinds): assert name not in diskread.KNOWN and name not in diskread.OWN, f"two switches {name}"; diskread.OWN[name] = kinds


def load():
    """all areas; one with an error is left out and named in FAILED, so that a unit at work in it does not stop the others"""
    for p in sorted((place.HERE / "areas").glob("[A-Z]*.py")):
        NOW[0] = p.stem; kept = dict(BASES), dict(FIX), list(MORE), dict(diskread.OWN)
        try: importlib.import_module("areas." + p.stem)
        except Exception as e:
            for now, was in zip((BASES, FIX, diskread.OWN), (kept[0], kept[1], kept[3])): now.clear(); now.update(was)
            MORE[:] = kept[2]; FAILED[p.stem] = "".join(traceback.format_exception_only(e)).strip()
    for area, slug, cases, check, mistakes in MORE:
        if slug not in FIX: FAILED[area] = f"also({slug}): no such fixture"; continue
        x = FIX[slug]; x["cases"] += [c for c in cases if c not in x["cases"]]; x["checks"].append(check); x["mistakes"].update(mistakes)
    have = {json.loads(l)["id"] for l in open(place.ROOT / "catalog/vmdk/cases.jsonl", encoding="utf-8")}
    for slug, x in list(FIX.items()):
        x["cases"] = [c for c in x["cases"] if c in have]
        for k in ("mistakes", "unread", "lenient_by"): x[k] = {c: v for c, v in x[k].items() if c in have}
        if not x["cases"]: del FIX[slug]


def chosen(slugs):
    """the slugs to work on (all without one), or an error: nothing is made of a design that did not load whole"""
    for a, why in FAILED.items(): print(f"areas/{a}.py does not load: {why}", file=sys.stderr)
    if missing := [s for s in slugs if s not in FIX]: sys.exit(f"no design: {' '.join(missing)}")
    if FAILED and not slugs: sys.exit("not all areas load")
    if held := [f"{s}: areas/{a}.py may have cases of it" for a in FAILED for s in slugs if s in (place.HERE / "areas" / f"{a}.py").read_text(encoding="utf-8")]: sys.exit("; ".join(held))
    return list(slugs) or list(FIX)


def full_path(x, files):
    """the manifest's field for a disk that names its parent by a full path alone, from its finished files"""
    holder, names = x["full"]; i = files[next(iter(x["files"]))]; at, n = f.text_place(i); b = i.get(at, n); assert b.count(holder.encode()) == 1 and f.key(i, "parentFileNameHint") == holder
    return {"placeholder": holder, "encoding": "ascii", "offsets": [at + b.index(holder.encode())], "names": names, "form": "native"}
def probe(x): """what the readers are asked about"""; return x["disk"] or Disk(0).done("")
def slices(disk):
    """what is read of a disk, (offset, length, holds, sha256): every range whole, but of zeros or an error over 256 MiB the two ends"""
    for at, n, holds, h in disk.ranges():
        if n > 256 * M: yield at, M, holds, h; yield at + n - M, M, holds, h
        else: yield at, n, holds, h


def listing(disk, start=0, length=None):
    """the range lines of the view"""
    stop = disk.size if length is None else start + length
    for at, n, holds, h in disk.ranges():
        a, b = max(at, start), min(at + n, stop)
        if a < b: assert holds != "data" or (a, b) == (at, at + n), "a lenient part has to hold whole ranges"; yield {"range": [a, b - a], **({"sha256": h} if holds == "data" else {"zeros": True} if holds == "zeros" else {"errors": {"read": "EIO"}})}


def lenient(slug):
    """the changes to the listing of a reader that reads on, as expect.tsv has them"""
    x = FIX[slug]
    if x["refuses"]: return [] if x["disk"] else None
    return [{"path": "volume", "field": "ranges", "value": [l for at, (n, d) in sorted(x["lenient"].items()) for l in listing(d, at, n)]}] if x["lenient"] else None


def relaxed(view, changes):
    """the listing with those changes"""
    for c in changes:
        for new in c["value"]:
            a, n = new["range"]; out = []
            for l in view[1:]:
                x, m = l["range"]
                if x + m <= a or a + n <= x: out.append(l); continue
                if x < a: out.append({**l, "range": [x, a - x]})
                if x + m > a + n: out.append({**l, "range": [a + n, x + m - a - n]})
            view = [view[0], *sorted(out + [new], key=lambda l: l["range"])]
    return view


def size(n): return next((f"{n // u} {w}" for u, w in ((1 << 40, "TiB"), (G, "GiB"), (M, "MiB"), (K, "KiB")) if n >= u and n % u == 0), f"{n} bytes")
def shows(d):
    if d is None: return "no disk that opens"
    who = {"/image": "the disk's own content", "/parent": "the parent's content"}; what = {"content": "", "hard": ", which does not compress,"}; runs = [r for r in d.runs if r[2] in what]
    parts = [f"{who.get(r[4], 'the content of ' + str(r[4]))}{what[r[2]]} at {r[0]}+{r[1]}" for r in runs] if len(runs) <= 12 else [f"{len(runs)} stretches of content"]
    given = [f"given bytes at {r[0]}+{r[1]}" for r in d.runs if r[2] == "bytes"]; parts += given if len(given) <= 12 else [f"{len(given)} stretches of given bytes"]
    parts += [f"an error for every sector of {r[0]}+{r[1]}" for r in d.runs if r[2] == "error"] + [f"no right value for {a}+{n}" for a, n in d.unsaid]
    return f"a disk of {size(d.size)}{'' if d.sector_open else f' with {d.sector}-byte sectors'}: " + "; ".join(parts + ["zeros elsewhere"] * any(r[2] == "zero" for r in d.runs))


load()
