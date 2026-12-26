#!/usr/bin/env python3
"""Writes the designs of the valid forms from the build check's recipes, and the plan. Runs in WSL as root, from the repository root.

  make-designs.py survey [ID...]        run each case's routes, take the first that a design can say (recipesteps.py), and keep what it needs
                                        in .corpus-work/squashfs/survey/<ID>.json: the design of an image of its own, tried here byte for byte
  make-designs.py check [ID...]         look at each surveyed image: the word of the driver's model (wrongreaders.py) against the catalog's, the case's
                                        rule on it and, for an edit, not before it, and the case's named readers. Writes survey/check.tsv (findings) and survey/proofs.tsv
  make-designs.py lighter [ID...]       survey images of over 100 KB packed made again with data that compresses, where the case stays the same
  make-designs.py distinct [ID...]      survey images whose files are empty or equal made again with files that say their own names, where the case stays the same
  make-designs.py sibling [ID...]       for each named reader a volume that differs only in the case, on which it reads as the right one does
  make-designs.py stronger [ID...]      the images of STRONGER, whose trees show more of a careless reader than the recipe's
  make-designs.py write [ID...]         write catalog/squashfs/designs/squashfs-<feature>-<nnn>.json from the survey, one image per case and per
                                        variant value (-v1, -v2, ...). Cases whose images are the same byte for byte share one
  make-designs.py content [SLUG...]     complete each design's `content` from its surveyed image: what the steps do not say of a file, and the
                                        files that the driver does not show
  make-designs.py plan                  write fixture-plan.tsv and .md from the designs and the survey: every case has a home or a reason
  make-designs.py breaks [RULE...]      try the broken forms of breaks.py and write their designs, break-shows.tsv and break-plan.tsv
  make-designs.py store [SLUG...]       each named reader on the images in the store, packed or not: store.tsv, and those that show nothing
  make-designs.py linux [SLUG...]       the driver's model on the stored images against the views (what Linux gave): names, errors, attributes, data
  make-designs.py readmes [SLUG...]     fill in the purpose in the readmes of the built fixtures, after `store`
  make-designs.py lack                  the cases with no design, and why

An image is tried by running the design's own steps here and comparing the bytes with the image the recipe made and checked.
"""
import collections
import hashlib
import json
import multiprocessing
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path[:0] = [str(HERE), str(ROOT / "tools" / "corpus" / "phase2"), str(ROOT / "tools" / "corpus" / "common")]
import memlimit  # noqa: E402,F401: a recipe with a file of gigabytes ends here, not the host
import phase2  # noqa: E402
import recipesteps as R  # noqa: E402
import wrongreaders  # noqa: E402
from recipesteps import B  # noqa: E402

BIG = Path("/root/corpus-big-squashfs")                          # surveyed images of over 1 GiB
CATALOG, WORK = ROOT / "catalog" / "squashfs", ROOT / ".corpus-work" / "squashfs" / "survey"
JOBS = int(os.environ.get("SQFS_JOBS", "1"))                  # processes; few, for the host has other work
LEFT_OUT = {("SQUASHFS-DIR-029", 0): "a listing that ends where its metadata block does: SQUASHFS-NAME-012 is that image"}
OTHER_KERNEL = {"SQUASHFS-XATTR-090": "the case is what a kernel without CONFIG_SQUASHFS_XATTR does"}
SKIP = {("SQUASHFS-XATTR-090", 0): "a kernel without CONFIG_SQUASHFS_XATTR; the image is that of SQUASHFS-SB-035", ("SQUASHFS-FILE-012", 0): "4 GiB of real data before the file: route 1 has a gap in its place", ("SQUASHFS-FILE-013", 0): "4 GiB of real data before the file: route 1 has a gap in its place",
        ("SQUASHFS-FILE-032", 0): "4 GiB of real data before the file: route 1 has a gap in its place"}                                                      # {(case, route): why}: routes a design is not made from


def execute(design, work):
    """The design's image, made by its own steps; {step: bytes of the image}"""
    import envlib
    import prepare
    envlib.use("squashfs")
    src, img = work / "source", work / "x-img0.dd"
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True)
    env = {"PATH": "/usr/sbin:/usr/bin:/sbin:/bin", "LC_ALL": "C.UTF-8", "TZ": "UTC", "HOME": str(work)}

    def run(argv):
        r = subprocess.run([os.fsencode(str(x)) for x in argv], env=env, capture_output=True, timeout=600)
        if r.returncode:
            raise R.CannotConvert(f"{' '.join(map(str, argv))[:200]}: exit {r.returncode}: {(r.stderr + r.stdout).decode(errors='replace').strip()[-300:]}")
    src.mkdir()
    for s in design["source"]:
        argv = prepare.source_argv(s["argv"], src, R.SEED)
        prepare.stays_in(argv, src)
        run(argv)
    tool, *args = design["configuration"]["format"]
    version = (design.get("writers") or {}).get("squashfs-tools")
    bins = {t: f"{B.PINS[p + ('@' + version if version and p == 'squashfs-tools' else '')]}/bin/{t}" for t, p in B.TOOLS.items()
            if p + ('@' + version if version and p == 'squashfs-tools' else '') in B.PINS}
    env["PATH"] = ":".join(dict.fromkeys(os.path.dirname(x) for x in bins.values())) + ":" + env["PATH"]
    run([bins.get(tool, tool), *(str(a).replace("$SRC", str(src)).replace("$IMG", str(img)) for a in args)])
    first = img.with_suffix(".first")
    shutil.copyfile(img, first)
    for s in design.get("steps") or []:
        run(["python3", str(HERE / "sqfsedit.py"), str(img), *s["argv"][2:]])
    return first, img


def sparse_copy(a, b):
    """An image with a gap is a file of over 4 GiB that takes a few blocks: it goes to the Linux disk, with a link in its place. On a Windows
    disk every byte would be written, and a read takes minutes"""
    if os.path.getsize(a) < 1 << 30:
        shutil.copyfile(a, b)
        return
    to = BIG / Path(b).name
    BIG.mkdir(parents=True, exist_ok=True)
    subprocess.run(["cp", "--sparse=always", str(a), str(to)], check=True)
    Path(b).unlink(missing_ok=True)
    os.symlink(to, b)


def differ(a, b):
    r = subprocess.run(["cmp", str(a), str(b)], capture_output=True, text=True)
    return r.stdout.strip() or r.stderr.strip() if r.returncode else None


def tagged(steps, case):
    return [{**({"where": "host"} if s[0] == "$SQFSEDIT" else {}), "case": [case], "argv": s} for s in steps]


def first_paths(blobs, content, prefix=""):
    """{blob: the path of the first file that begins with it}: each file's data gets its own path as identity"""
    names = {}
    by = {i: k for k, (_, i, _) in blobs.made.items()}
    taken = set()
    for path, ranges in content.items():
        for r in ranges or []:
            k = by.get(r.get("identity"))
            if k and k not in names and "at" not in r and r["offset"] == 0 and path not in taken and path.isprintable() and path.isascii():
                names[k] = path
                taken.add(path)
    return names


def image_content(blobs, img, offset):
    """The design's `content` of each file of an image: what its bytes are made of"""
    im, out = B.sqfs.Image(str(img), offset), {}
    for p, i in im.walk():
        if i.inode_type in (2, 9) and i.file_size:
            if i.file_size > 64 << 20:
                raise R.CannotConvert("a large file beside other sources")
            try:
                data = im.content(i)
            except B.sqfs.SqfsError:                           # no reader gives it: nothing to say of its bytes
                continue
            out[os.fsdecode(p)] = blobs.ranges([(0, data)], i.file_size)
    return out


def convert(key, folder=None, names=None):
    """[{case, route, variant, design parts...}] of a route, one per variant value the recipe runs; R.CannotConvert or a text when not"""
    out = []
    ctx, err = R.play(R.Recording, key, names or {}, folder)
    try:
        if err:
            return None, str(err)[:400], None
        got = R.primary(ctx)
        for v, (prefix, (path, offset)) in enumerate(sorted(got.items())):
            p = os.path.realpath(path)
            made = ctx.made_by.get(p)
            if not isinstance(made, R.Made):
                return None, f"{prefix}{made or 'an image of no writer run'}", None
            edits = made.edits or R.editor_steps(made.copy, p, offset)
            unit = {"case": key[0], "route": key[1], "variant": prefix.strip()[1:-1], "format": made.format, "source": made.steps, "edits": edits,
                    "root": made.root, "writers": made.writers, "offset": offset, "content": made.content}
            if not made.root:
                unit["content"] = {**made.content, **image_content(ctx.blobs, made.copy, offset)}
            unit["bytes"] = os.path.getsize(p)
            keep = WORK / "img" / f"{key[0]}.r{key[1]}-{v}.sqfs"          # `joined` gives it its number
            keep.parent.mkdir(parents=True, exist_ok=True)
            if not folder:
                shutil.copyfile(made.copy, keep.with_suffix(".first"))
                sparse_copy(p, keep)
                unit["image"] = str(keep)
            out.append(unit)
        names2 = {}
        for u in out:
            names2.update({k: v for k, v in first_paths(ctx.blobs, u["content"]).items() if k not in names2})
        return out, None, names2
    finally:
        if ctx:
            shutil.rmtree(ctx.tmp, ignore_errors=True)


ACCEPTED = {  # {design: [(text, reason)]}: what the build saw and what was judged to be right; `content` puts it into the design
    "squashfs-dir-040": [('"path": "/a/f1", "fact": "entry"', "unsquashfs stops at a folder that is in itself, so the dump ends there")],
    "squashfs-xattr-006": [('"fact": "xattrs", "view": []', "Linux leaves an attribute of an unknown type out of the list; the dump has all that is stored")],
    "squashfs-xattr-091": [("reader word of SQUASHFS-XATTR-091: error-on-access", "a name with a 0 byte in it cannot be asked for through the VFS")],
    "squashfs-xattr-092": [("reader word of SQUASHFS-XATTR-092: error-on-access", "the VFS gives user. attributes only of files, folders and sockets; the list has the name")],
    "squashfs-xattr-094": [("reader word of SQUASHFS-XATTR-094: error-on-access", "the VFS takes a list of at most 65536 bytes")],
    "squashfs-xattr-008": [("reader word of SQUASHFS-XATTR-008: error-on-access", "the list gives the bare prefix, and the VFS above the driver refuses to be asked for it")],
    "squashfs-xattr-010": [("reader word of SQUASHFS-XATTR-010: error-on-access", "the list gives the long name, and the VFS above the driver refuses to be asked for it")],
    "squashfs-name-006": [('"path": "/.', "the stored . and .. are given beside those that the driver makes up; a walk goes into neither")],
    "squashfs-name-007": [('"path": "/a', "the view has the name up to its 0 byte, as the C library does; the dump has all of its bytes")],
    "squashfs-name-010": [("content of /aa at 0", "two entries have this name, and a lookup gives the first")],
    "squashfs-dir-045": [('"fact": "entry", "view": "not shown", "dump": "present"', "the C library's readdir leaves out an entry with the inode number 0, here /a"),
                         ("content of /a/f1:", "in /a, which the listing leaves out")],
}


def design_of(unit, slug):
    if unit["format"][0] == "gensquashfs" and not {"-k", "--keep-time"} & set(unit["format"]):   # it gives every file the default time
        unit = {**unit, "source": [s for s in unit["source"] if s[:2] != ["$OPS", "times"]]}
    return {"slug": slug, "purpose": "", "seed": R.SEED,
            "configuration": {"size": "none", "format": unit["format"], **({"mount": [f"offset={unit['offset']}"]} if unit["offset"] else {})},
            **({"writers": unit["writers"]} if unit["writers"] else {}),
            "source": tagged(unit["source"], unit["case"]) or [{"case": [unit["case"]], "argv": ["touch", "$SRC"]}],
            **({"steps": tagged(unit["edits"], unit["case"])} if unit["edits"] else {}),
            **({"content": unit["content"]} if unit["content"] else {})}


def joined(old, new, left, alts):
    """(units, alternatives of the rule that none of their images holds): all units of the first route, and of a later one those that
    hold an alternative no image before them does"""
    import tally
    import tally_squashfs as T
    first, left = left is None, set(range(len(alts))) if left is None else left
    out = list(old)
    for u in new:
        got = set()
        if left:
            facts = T.facts(u["image"])
            got = {n for n in left if tally.evaluate_all([alts[n]], facts, T.VOLUME_PREFIXES) is not None}
        if first or got:
            left = left - got
            img = Path(u["image"])
            to = img.with_name(f"{u['case']}.{len(out)}.sqfs")
            for a, b in ((img, to), (img.with_suffix(".first"), to.with_suffix(".first"))):
                if a.exists() and a != b:
                    a.replace(b)
            out.append({**u, "image": str(to)})
        else:
            Path(u["image"]).unlink()
            Path(u["image"]).with_suffix(".first").unlink(missing_ok=True)
    return out, left


def survey(case):
    B.read_catalog() if not B.LIVE else None
    os.umask(0o022)
    import tally
    why, res, left, alts = {}, None, None, tally.parse(tally.load_rules("squashfs")[case][0])
    for key in sorted(k for k in B.LIVE if k[0] == case):
        if key in SKIP:
            why[key[1]] = SKIP[key]
            continue
        try:
            units, err, names = convert(key)
            if units and names:
                units, err, _ = convert(key, None, names)
            if not units:
                why[key[1]] = err
                continue
            for u in units:
                work = Path(f"/run/sqfscorpus/design.try.{os.getpid()}")
                try:
                    first, img = execute(design_of(u, "x"), work)
                    keep = Path(u["image"])
                    u["same"] = differ(first, keep.with_suffix(".first")) or differ(img, keep) or "same"
                    if not u["edits"]:
                        keep.with_suffix(".first").unlink()     # with edits it stays: check looks for the form in it
                    if u["same"] != "same":
                        sparse_copy(img, keep.with_suffix(".design"))
                finally:
                    shutil.rmtree(work, ignore_errors=True)
            if any(u["same"] != "same" for u in units):
                why[key[1]] = "not the same: " + "; ".join(u["same"] for u in units)[:300]
                res = res or {"case": case, "route": key[1], "units": units, "why": why}
                continue
            if res is None or any(u["same"] != "same" for u in res["units"]):
                res = {"case": case, "route": key[1], "units": [], "why": why}
                left = None
            res["units"], left = joined(res["units"], units, left, alts)
            if not left:
                break
        except R.CannotConvert as e:
            why[key[1]] = str(e)
        except Exception as e:
            import traceback
            at = traceback.extract_tb(e.__traceback__)[-1]
            why[key[1]] = f"{type(e).__name__}: {str(e)[:300]} ({os.path.basename(at.filename)}:{at.lineno})"
    res = res or {"case": case, "units": [], "why": why}
    (WORK / f"{case}.json").write_text(json.dumps(res, ensure_ascii=True, indent=1), encoding="utf-8", newline="\n")
    ok = "ok " if res["units"] and all(u["same"] == "same" for u in res["units"]) else "-- "
    return f"{ok}{case} route {res.get('route')} {len(res['units'])} units " + ("" if ok == "ok " and not why else json.dumps(why)[:500])


def checked(case):
    """`check`, or where it was after ten minutes: one slow reader must not hold up the rest"""
    import signal
    import traceback

    def late(*_):
        raise TimeoutError(" < ".join(f"{x.name}:{x.lineno}" for x in reversed(traceback.extract_stack()[:-1]))[:300])
    signal.signal(signal.SIGALRM, late)
    signal.alarm(600)
    try:
        return check(case)
    except TimeoutError as e:
        return [(case, "all", f"readers: more than ten minutes: {e}")]
    finally:
        signal.alarm(0)


def check(case):
    """[(case, image, what is wrong)] of a case's surveyed images"""
    import tally
    import tally_squashfs as T
    rec = json.loads((WORK / f"{case}.json").read_text(encoding="utf-8"))
    rule, want = tally.load_rules("squashfs")[case][0], records()[case]["expected"]["reader"]
    alts, out, ever = tally.parse(rule), [], {}

    def held(p):
        return tally.evaluate_all(alts, T.facts(p), T.VOLUME_PREFIXES) is not None
    has, quiet, silent, forms = [], [], [], []                                         # has: which images hold the rule
    for u in rec["units"]:
        img, step = Path(u["image"]), "model"
        has.append(False)
        try:
            word, why = wrongreaders.predict(img, phase2.LOOKED_UP.get(case, ()))
            if word != want and case not in OTHER_KERNEL:
                out.append((case, img.name, f"model: {word} ({why}), the catalog says {want}"))
            step = "tally"
            first = img.with_suffix(".first")
            edited = bool(u["edits"]) and first.is_file()
            if edited and held(first):
                out.append((case, img.name, f"rule: holds before the edit: {rule}"))
            has[-1] = held(img)
            if not has[-1]:                                     # the recipe's comparison image, when another one has the form
                out.append((case, img.name, "control"))
                continue
            step = "readers"
            got = wrongreaders.proofs(img, [case], base=first if u["edits"] and first.is_file() else None)
            for _, r, v, where in got:
                ever.setdefault(r, set()).add(v)
                if v == wrongreaders.NOTHING:
                    quiet.append((r, img))
                out.append((case, img.name, f"proof: {r}: {v}: {where}"))
            facts = T.facts(img)
            forms.append({n for n, a in enumerate(alts) if tally.evaluate_all([a], facts, T.VOLUME_PREFIXES) is not None})
            if got and all(v == wrongreaders.NOTHING for _, _, v, _ in got):
                silent.append((len(has) - 1, len(forms) - 1, img.name))
        except MemoryError:
            out.append((case, img.name, f"{step}: more memory than memlimit.py gives"))
        except Exception as e:
            out.append((case, img.name, f"{step}: {type(e).__name__}: {str(e)[:200]}"))
    for n, k, name in silent:                                   # an image that no reader misreads goes, when others show the case and its form
        rest = set().union(*(f for j, f in enumerate(forms) if j != k and j not in {x for _, x, _ in silent}))
        if len(silent) < len(forms) and forms[k] <= rest:
            has[n] = False
            out.append((case, name, "control: shows nothing that another image of the case does not"))
        else:
            out.append((case, name, "readers: none shows it"))
    if not any(has):
        out.append((case, "all", f"rule: does not hold: {rule}"))
    (WORK / f"{case}.held").write_text(json.dumps(has), encoding="utf-8", newline="\n")
    out += [(case, "all", f"readers: shows on no image: {r}") for r, v in ever.items() if v == {wrongreaders.NOTHING}]
    f = WORK / f"{case}.sibling.json"                            # `sibling`: a volume with the case's structure and without its value, where the reader is right
    near = json.loads(f.read_text(encoding="utf-8")) if f.is_file() else {}
    out += [(case, "all", f"proof: {r}: agrees on {near[r]}" if near.get(r) else f"readers: no sibling: {r}") for r in ever]
    return out


def packed(img):
    return len(subprocess.run(["zstd", "-3", "-q", "-c", str(img)], capture_output=True, check=True).stdout)


def lighter(case):
    """[line] : a case's images of more than 100 KB packed, made again with data that compresses (stream 2) in place of random data. The new one is
    taken when the case's rule holds in the same forms, the driver's model gives the same word, each named reader the same kind of
    difference, and, for an edit, no byte has moved"""
    import copy

    import tally
    import tally_squashfs as T
    f = WORK / f"{case}.json"
    rec, out = json.loads(f.read_text(encoding="utf-8")), []
    B.read_catalog() if not B.LIVE else None
    alts = tally.parse(tally.load_rules("squashfs")[case][0])
    rules = {c: tally.parse(x[0]) for c, x in tally.load_rules("squashfs").items() if x[0] != "-"}

    def seen(img, first):
        facts = T.facts(img)
        return ({n for n, a in enumerate(alts) if tally.evaluate_all([a], facts, T.VOLUME_PREFIXES) is not None},
                wrongreaders.predict(img, phase2.LOOKED_UP.get(case, ()))[0], len(facts["objects"]),
                [(r, v) for _, r, v, _ in wrongreaders.proofs(img, [case], base=first)]), {c for c, x in rules.items() if tally.evaluate_all(x, facts, T.VOLUME_PREFIXES) is not None}
    for u in rec["units"]:
        img = Path(u["image"])
        before = packed(img) if img.stat().st_size > 100000 else 0
        if before < 100000:
            continue
        v = copy.deepcopy(u)
        for x in v["source"]:
            if x[0] == "$CONTENT" and "--stream" in x:
                x[x.index("--stream") + 1] = "2"
            elif x[:2] == ["$OPS", "data"]:
                x[4:] = [re.sub(r"^(\d+)=1:(\d+:\d+:)", r"\1=2:\2", a) for a in x[4:]]
        if v["source"] == u["source"]:
            out.append(f"{img.name}\tno random data that a step names: {before}")
            continue
        for ranges in v["content"].values():
            for x in ranges or []:
                if x.get("kind") == "content":
                    x["stream"] = 2
        work = Path(f"/run/sqfscorpus/lighter-{case}-{os.getpid()}")
        try:
            first, made = execute(design_of(v, "squashfs-x"), work)
            (old, had), (new, has) = seen(img, img.with_suffix(".first") if u["edits"] else None), seen(made, first if u["edits"] else None)
            size = packed(made)
            if old != new:
                out.append(f"{img.name}\tkept, {before}: differs: {[(a, b) for a, b in zip(old, new) if a != b]}"[:400])
            elif u["edits"] and made.stat().st_size != img.stat().st_size:
                out.append(f"{img.name}\tkept, {before}: an edit, and the bytes move")
            elif size > before * .7:
                out.append(f"{img.name}\tkept, {before}: no smaller, {size}")
            else:
                for a, b in ((made, img), (first, img.with_suffix(".first"))):
                    if b.exists():
                        shutil.copyfile(b, b.with_name(b.name + ".heavy"))
                        shutil.copyfile(a, b)
                u.update(source=v["source"], content=v["content"], bytes=made.stat().st_size, lighter="content stream 2 for the recipe's random data")
                out.append(f"{img.name}\tLIGHTER {before} -> {size}\tno longer {', '.join(sorted(c[9:] for c in had - has))}\tnow {', '.join(sorted(c[9:] for c in has - had))}")
        except Exception as e:
            out.append(f"{img.name}\tkept, {before}: {type(e).__name__}: {str(e)[:200]}")
        finally:
            shutil.rmtree(work, ignore_errors=True)
    f.write_text(json.dumps(rec, ensure_ascii=True, indent=1), encoding="utf-8", newline="\n")
    return out


SAME_DATA = re.compile(r"duplicat|identical|same (data|content|bytes|block)|shar(e|ed|ing) ", re.I)   # cases about files with the same data


def distinct(u, moves):
    """The unit with files that each say which one they are, in place of empty and equal ones: with sizes that differ (`moves`), or of
    the sizes that the recipe gives; None when it has no equal files"""
    import copy

    import ops
    v, seen, n = copy.deepcopy(u), collections.Counter(), 0
    for s in v["source"]:
        if s[:2] == ["$OPS", "files"]:
            seen[s[3]] += len(list(ops.names(s[4:])))
    for s in v["source"]:
        if s[:2] == ["$OPS", "files"] and (seen[s[3]] > 1):
            size = len(ops.data_of([s[3]] if s[3] else []))
            if moves:
                size = f"{max(size, 9) + 5 * n % 40}+3"
            elif size < 8:
                continue
            gone, s[1:] = list(ops.names(s[4:])), ["named", s[2], str(size), *s[4:]]
        elif s[:2] == ["$OPS", "numbered"] and s[6][:1] != "@":
            size = len(s[6].replace("{n}", "")) // 2 + s[6].count("{n}") * len(s[3])
            gone = [s[5].replace("{n}", str(int(s[3]) + k).zfill(len(s[3]))) for k in range(int(s[4]))]
            s[6] = f"@{max(size, 9)}" + ("+3" if moves else "")
        else:
            continue
        n += 1
        top = "/" + s[2].removeprefix("$SRC").strip("/")
        for g in gone:
            v["content"].pop(f"{top.rstrip('/')}/{g}", None)
    return v if n else None


def marked_value(source, img):
    """The attributes' file with a value of 20 bytes, its size before it, in the first block where the shared value's offset leads a reader that
    leaves the block out of the reference"""
    import sqfs
    i = sqfs.Image(img)
    off = next(e.val.ref & 0xFFFF for x in i.inodes for e in (i.xattr_list(x) if getattr(x, "xattr", wrongreaders.NONE32) != wrongreaders.NONE32 else []) if e.ool and e.val.ref >> 16)
    first = i.xattr_table.blocks[0]
    raw = wrongreaders.Right(img)
    raw.mount()
    data = raw.meta(raw.kv_at)[0]
    mark = (20).to_bytes(4, "little") + b"the wrong metablock!"
    out = []
    for s in source:
        s = list(s)
        for k, a in enumerate(s):
            m = re.fullmatch(r"(user\.\w+=0x)([0-9a-f]+)", str(a))
            if m:
                v = bytes.fromhex(m[2])
                at = data.find(v[:64])
                if len(v) > 100 and 0 <= at <= off and off + len(mark) <= min(len(data), at + len(v)):
                    v = v[:off - at] + mark + v[off - at + len(mark):]
                    s[k] = m[1] + v.hex()
        out.append(s)
    return out if out != [list(s) for s in source] else None


TIMES = ["$OPS", "times", "$SRC", "1000000000"]
MK = ["mksquashfs", "$SRC", "$IMG", "-mkfs-time", "1700000000", "-noappend"]
def scaled(steps):
    """The tree with blocks of 4096 bytes in place of 131072: what is over a whole number of blocks stays"""
    def less(m):
        n = int(m[0])
        return str(n // 131072 * 4096 + n % 131072)
    return [[re.sub(r"(?<![\w.-])\d{6,}(?![\w.-])", less, y) if x[-1] != "1000000000" else y for y in x] for x in steps]


def small_blocks(form, _):
    at = next((k for k, y in enumerate(form) if y in ("-b", "--block-size")), None)
    if at is not None:
        return [*form[:at + 1], "4096", *form[at + 2:]]
    return [*form, "-b", "4096"] if form[0] == "mksquashfs" else [form[0], "--block-size", "4096", *form[1:]]


def one_more(stream, size):
    """The tree with another file behind the duplicates: where a reader that lets each file's blocks follow the last file's finds its data.
    `stream` 1: all blocks random, so stored as they are and of one length, and what lies there is read without an error."""
    def source(steps, _):
        steps = scaled([x for x in steps if "$SRC/zz" not in x])
        if stream == "1":
            steps = [[re.sub(r"=2:", "=1:", y) if x[:2] == ["$OPS", "data"] else "1" if x[k - 1] == "--stream" else y for k, y in enumerate(x)] for x in steps]
        more = ["$CONTENT", "write", "$SRC/zz", "--seed", "$SEED", "--identity", "/zz", "--size", str(size), "--stream", stream]
        return [*steps[:-1], more, steps[-1]]
    return source


def without_setfattr(steps, _):
    return [x for x in steps if x[0] != "setfattr"]


def given_by_writer(form, steps):
    """The attributes as pseudo definitions: a folder of the host takes about 4000 bytes of them for one file (ext4), the writer any. In base64
    where they are not text: mksquashfs 4.7.5 breaks down on a value in hex"""
    import base64
    out = []
    for x in steps:
        if x[0] == "setfattr":
            data = bytes.fromhex(x[x.index("-v") + 1][2:])
            out += ["-p", f"{x[-1].removeprefix('$SRC/')} x {x[x.index('-n') + 1]}=" + (data.decode() if data.isascii() else "0s" + base64.b64encode(data).decode())]
    return [*form, *out]


def smaller(steps, _):
    """The tree for small_blocks: what a case about stored blocks holds of random bytes, in blocks of 4096"""
    return [["10000" if y == "100000" else y for y in x] for x in scaled(steps)]


STRONGER = {  # {(case, unit): the tree and options in place of the recipe's, or a function of (source, image)}: where a careless reader shows more
    ("SQUASHFS-DIR-030", 5): ([["mkdir", "$SRC/d"], ["$OPS", "named", "$SRC/d", "20+3", "n{00000000000000000000000..00000000000000000000253}"],
                               ["$OPS", "named", "$SRC/d", "31", "o" + "o" * 43], TIMES], MK, "a compressed block, and behind it the root's listing in one that is stored"),
    ("SQUASHFS-EXPORT-009", 1): ([["$OPS", "named", "$SRC", "20+3", "f{0000..1023}"], TIMES], [*MK, "-exports"], "1025 entries: a compressed block and a stored one, with no flag that says so"),
    ("SQUASHFS-DIRIDX-001", 0): ([["mkdir", "$SRC/a", "$SRC/big"], ["$OPS", "named", "$SRC/a", "20+3", "x{0..8}"],
                                  ["$OPS", "named", "$SRC/big", "20+3", "f{00000000000000000000000000000..00000000000000000000000000256}"], TIMES], MK,
                                 "a folder before it, so that the listing does not begin where its metadata block does"),
    **{(f"SQUASHFS-DUP-{n}", 0): (one_more("2" if n == "008" else "1", size), None, "another file's blocks lie behind the duplicate's")
       for n, size in (("001", 12288), ("003", 12288), ("005", 12288), ("006", 24576), ("007", 12288), ("008", 12288), ("009", 8192), ("021", 12288))},
    **{(f"SQUASHFS-DUP-{n}", 0): (one_more("1", size), small_blocks, "another file's blocks lie behind the duplicate's")
       for n, size in (("012", 4096), ("013", 4096), ("016", 8192), ("018", 8192), ("020", 4096))},
    **{(f"SQUASHFS-SPARSE-{n}", 0): (one_more("1", 8192), small_blocks, "another file's blocks lie where a hole that takes room leads")
       for n in ("007", "009")},
    **{(f"SQUASHFS-{n}", k): (smaller, small_blocks, "small blocks: the case needs blocks that do not shrink, not large ones")
       for n, units in (("COMP-020", 1), ("COMP-021", 1), ("COMP-030", 5), ("COMP-031", 1), ("FILE-024", 1), ("META-011", 1), ("SB-061", 1), ("SPARSE-004", 1), ("SPARSE-021", 1)) for k in range(units)},
    ("SQUASHFS-XATTR-018", 0): (without_setfattr,
                                lambda form, _: [*(y for y in form if y != "-xattrs"), "-xattrs-add", "user.big=" + "".join(f"value at {n:05d}\n" for n in range(0, 40000, 15))[:40000]],
                                "text that says its place, given by the writer: a folder of the host takes no value of 40000 bytes"),
    **{(f"SQUASHFS-XATTR-{n}", 0): (without_setfattr, given_by_writer, "attributes given by the writer: a folder of the host does not take them") for n in ("037", "080")},
    ("SQUASHFS-XATTR-027", 0): ([["mkdir", "-p", "$SRC/d"], ["$OPS", "files", "$SRC/d", "", "f{0001..5000}"],
                                 ["$OPS", "series", "$SRC/list", "0001", "5000", "f{n} x user.id=v{n}"], TIMES],
                                [MK[0], "$SRC/d", *MK[2:], "-noX", "-pf", "$SRC/list"], "attributes from one list, not from 5000 steps"),
    ("SQUASHFS-INODE-033", 0): ([["mkdir", "-p", "$SRC/dirA", "$SRC/dirB/d"], ["$OPS", "files", "$SRC/dirA", b"dirA/a line".hex(), "a"],
                                 ["$OPS", "files", "$SRC/dirA", b"dirA/b line".hex(), "b"], ["$OPS", "files", "$SRC/dirB", b"dirB/c line".hex(), "c"],
                                 ["ln", "$SRC/dirB/c", "$SRC/dirB/d/e"], TIMES], None,
                                "a folder is appended, and the file in it has its inode already: the folder's has the highest number"),
    ("SQUASHFS-SYMLINK-002", 0): ([["ln", "-s", "-n", "/share/lib/target", "$SRC/link"], TIMES], None, "a target that is no path of the machine that built it"),
    ("SQUASHFS-XATTR-016", 0): (marked_value, None, "another value lies in the first block, where the offset alone leads"),
}


def stronger(case):
    """[line]: the images of STRONGER, taken when the case's rule holds and the model gives the catalog's word"""
    import tally
    import tally_squashfs as T
    B.read_catalog() if not B.LIVE else None
    rec, out = json.loads((WORK / f"{case}.json").read_text(encoding="utf-8")), []
    alts = tally.parse(tally.load_rules("squashfs")[case][0])
    for (c, n), (source, form, why) in STRONGER.items():
        if c != case:
            continue
        u = rec["units"][n]
        img = Path(u["image"])
        source, form = source(u["source"], img) if callable(source) else source, form(u["format"], u["source"]) if callable(form) else form
        if source is None:
            out.append(f"{img.name}\talready so")
            continue
        v = {**u, "source": source, "format": form or u["format"], "content": {}}
        work = Path(f"/run/sqfscorpus/stronger-{case}-{os.getpid()}")
        try:
            first, made = execute(design_of(v, "squashfs-x"), work)
            facts, word = T.facts(made), wrongreaders.predict(made)[0]
            held = {k for k, a in enumerate(alts) if tally.evaluate_all([a], facts, T.VOLUME_PREFIXES) is not None}
            if not held or word != records()[case]["expected"]["reader"]:
                raise SystemExit(f"{img.name}: holds {held}, {word}")
            shutil.copyfile(made, img)
            if u["edits"]:
                shutil.copyfile(first, img.with_suffix(".first"))
            u.update(source=source, format=v["format"], content=v["content"], bytes=made.stat().st_size, stronger=why)
            out.append(f"{img.name}\tSTRONGER {made.stat().st_size} bytes, holds {held}: " + "; ".join(f"{r}: {x}: {y}" for _, r, x, y in wrongreaders.proofs(img, [case])))
        finally:
            shutil.rmtree(work, ignore_errors=True)
    (WORK / f"{case}.json").write_text(json.dumps(rec, ensure_ascii=True, indent=1), encoding="utf-8", newline="\n")
    return out


def lessened(u):
    """[(what is different, unit)]: the unit with one thing less, the nearest first: a writer's option left out, a source step, half of the names of a
    step or all but one, a count halved"""
    import copy

    import ops
    form, src = u["format"], u["source"]
    k = next((i for i, a in enumerate(form) if a == "-mkfs-time"), 0)
    fixed = {"$SRC", "$IMG", "-mkfs-time", "1700000000", "-noappend", "-D", "-q", "-f"}
    i = 1
    while i < len(form):
        n = 1 + (i + 1 < len(form) and form[i][:1] == "-" and form[i + 1][:1] != "-" and form[i + 1] not in fixed)
        if form[i][:1] == "-" and form[i] not in fixed:
            yield "without " + " ".join(form[i:i + n])[:60], {**u, "format": form[:i] + form[i + n:]}
        i += n if i != k else 2
    lists = {"files": 4, "named": 4, "nodes": 5, "links": 3, "folders": 2}
    for part, what in ((2, "half of the names of every step"), (0, "one name in every step")):
        v = [[*s[:lists[s[1]]], *(lambda n: n[:len(n) // part if part and len(n) > 1 else 1])(list(ops.names(s[lists[s[1]]:])))]
             if s[0] == "$OPS" and s[1] in lists else list(s) for s in src]
        if v != src and sum(s[0] == "$OPS" and s[1] in lists for s in src) > 1:
            yield what, {**u, "source": v}
    for i, s in enumerate(src):
        if s[0] == "$OPS" and s[1] in ("files", "named", "nodes", "links", "folders"):
            at = {"files": 4, "named": 4, "nodes": 5, "links": 3, "folders": 2}[s[1]]
            names = list(ops.names(s[at:]))
            for keep in dict.fromkeys((len(names) - 1, len(names) // 2, 1)):
                if 0 < keep < len(names):
                    v = copy.deepcopy(src)
                    v[i] = [*s[:at], *names[:keep]]
                    yield f"{s[1]}: {keep} of {len(names)} names", {**u, "source": v}
        elif s[0] == "$OPS" and s[1] == "numbered" and int(s[4]) > 1:
            for keep in dict.fromkeys((int(s[4]) - 1, int(s[4]) // 2, 1)):
                v = [list(x) for x in src]
                v[i][4] = str(keep)
                for x in v:
                    if x[:2] == ["$OPS", "owners"] and x[2:4] == s[2:4]:
                        x[4] = str(min(int(x[4]), keep))
                yield f"numbered: {keep} of {s[4]} files", {**u, "source": v}
        elif s[0] == "$OPS" and s[1] == "data" and int(s[3]) > 1:
            whole = [x for x in s[4:] if not re.match(r"\d+=(?:00)\*", x)]
            ends = sorted((int(x.split("=")[0]), int(x.split(":")[2])) for x in whole if re.fullmatch(r"\d+=[12]:\d+:\d+:.*", x))
            if len(ends) == len(whole):
                at, more = 0, []
                for a, n in [*ends, (int(s[3]), 0)]:
                    more += [f"{at}=2:{at}:{a - at}:fill"] if a > at else []
                    at = a + n
                if more:
                    v = [list(x) for x in src]
                    v[i] = [*s[:4], *sorted([*whole, *more], key=lambda x: int(x.split("=")[0]))]
                    yield f"{s[2]}: data where its holes are", {**u, "source": v}
            for size in dict.fromkeys((int(s[3]) // 2, 100)):
                parts = [x for x in s[4:]]
                if size < int(s[3]) and len(parts) == 1 and re.fullmatch(r"0=[12]:\d+:\d+:.*", parts[0]):
                    v = [list(x) for x in src]
                    v[i] = [*s[:3], str(size), re.sub(r"^(0=[12]:\d+:)\d+", rf"\g<1>{size}", parts[0])]
                    yield f"data: {size} of {s[3]} bytes", {**u, "source": v}
        elif s[0] == "$CONTENT" and "--size" in s:
            j = s.index("--size") + 1
            for size in dict.fromkeys((int(s[j]) // 2, 100)):
                if 0 < size < int(s[j]):
                    v = [list(x) for x in src]
                    v[i][j] = str(size)
                    yield f"{s[2]}: {size} of {s[j]} bytes", {**u, "source": v}
    for i, s in enumerate(src):
        if s[:2] != ["$OPS", "times"] and s[0] != "mkdir":
            yield "without the step " + " ".join(map(str, s))[:60], {**u, "source": src[:i] + src[i + 1:]}
    plain = ["mksquashfs", "$SRC", "$IMG", "-mkfs-time", "1700000000", "-noappend"]
    if form[0] == "mksquashfs" and form != plain:
        yield "with the writer's own options", {**u, "format": plain}
    if form[0] == "mksquashfs":
        yield "without an export table", {**u, "format": [*form, "-no-exports"]}
        yield "everything stored as it is", {**u, "format": [*form, "-noI", "-noD", "-noF", "-noX", "-noId"]}
        for c in ("gzip", "xz"):
            at = form.index("-comp") if "-comp" in form else None
            yield f"-comp {c}", {**u, "format": [*(form if at is None else form[:at] + form[at + 2:]), "-comp", c]}
        yield "one file in every tree", {**u, "source": [["$OPS", "named", "$SRC", "400", "f"]]}


def siblings(case):
    """[line]: for each reader of the case's lines a volume that has the case's structure (wrongreaders.keeps) and lacks only its value: made from the case's design with one thing less, or the
    volume before its edit, and there the reader gives what the right one gives. survey/<ID>.sibling.json keeps what it was"""
    import tally
    import tally_squashfs as T
    B.read_catalog() if not B.LIVE else None
    rec = json.loads((WORK / f"{case}.json").read_text(encoding="utf-8"))
    names = wrongreaders.named().get(case, [])
    alts, got, left = tally.parse(tally.load_rules("squashfs")[case][0]), {}, list(names)
    partial = "each form" in (tally.load_rules("squashfs")[case][1] if len(tally.load_rules("squashfs")[case]) > 1 else "")

    def held(facts):
        return {n for n, a in enumerate(alts) if tally.evaluate_all([a], facts, T.VOLUME_PREFIXES) is not None}

    sized = {"block-128k", "size-20-bits"}                     # for these the size of the blocks is the value

    def agree(img, what):
        right = None
        if left and not wrongreaders.keeps(img, case):         # any reader agrees where the structure is not
            return
        for r in list(left):
            right = right or wrongreaders.shown(wrongreaders.look(img, wrongreaders.Right))
            if right is not None and right == wrongreaders.shown(wrongreaders.look(img, wrongreaders.readers()[r])):
                got[r] = what
                left.remove(r)
    until = time.monotonic() + 420                             # a tree of thousands takes minutes each time
    units = [u for _, u in with_form(case, rec["units"])]
    for u in units:
        first = Path(u["image"]).with_suffix(".first")
        if left and u["edits"] and first.is_file():
            agree(first, "the volume before the edit")
    forms = [held(T.facts(u["image"])) for u in units] if left else []
    for u, has in zip(units, forms):                            # a case with several forms: the image of another one
        for v, other in zip(units, forms):
            if left and partial and u is not v and not has & other:
                agree(v["image"], "the case's other form")
    for u, has in zip(units, forms):
        tried = 0
        for what, v in lessened(u) if left else ():
            if not left or tried >= 24 or time.monotonic() > until:
                break
            if re.match(r"without (-b|--block-size) ", what) and not set(left) <= sized:
                continue
            tried += 1
            work = Path(f"/run/sqfscorpus/sibling-{case}-{os.getpid()}")
            try:
                _, made = execute(design_of({**v, "edits": []}, "squashfs-x"), work)
                if not held(T.facts(made)) & has:
                    agree(made, what)
            except (Exception, SystemExit):
                continue
            finally:
                shutil.rmtree(work, ignore_errors=True)
    (WORK / f"{case}.sibling.json").write_text(json.dumps(got, indent=1), encoding="utf-8", newline="\n")
    return [f"{case}\t{r}\t{got.get(r, 'NO SIBLING')}" for r in names]


RANK = {wrongreaders.OTHER: 2, wrongreaders.REFUSES: 1}


def told_apart(case):
    """[line]: a case's images made again with files that can be told apart (`distinct`), where the case stays the same"""
    import tally
    import tally_squashfs as T
    f = WORK / f"{case}.json"
    rec, out = json.loads(f.read_text(encoding="utf-8")), []
    B.read_catalog() if not B.LIVE else None
    alts = tally.parse(tally.load_rules("squashfs")[case][0])
    if SAME_DATA.search(records()[case]["scenario"]) or case.startswith("SQUASHFS-DUP"):
        return [f"{case}\tleft: it is about files with the same data"]

    def seen(img, first):
        facts = T.facts(img)
        proofs = {}
        for _, r, v, _ in wrongreaders.proofs(img, [case], base=first):
            proofs[r] = max(proofs.get(r, 0), RANK.get(v, 0))
        return ({n for n, a in enumerate(alts) if tally.evaluate_all([a], facts, T.VOLUME_PREFIXES) is not None},
                wrongreaders.predict(img, phase2.LOOKED_UP.get(case, ()))[0], len(facts["objects"]), proofs)
    for u in rec["units"]:
        img, why, old = Path(u["image"]), [], None
        fixed = any(re.search(r"raw:|^insert$|^cut$|^grow$", str(a)) for e in u["edits"] for a in e)
        for moves in (True, False):
            v = distinct(u, moves)
            if v is None or moves and fixed:
                continue
            work = Path(f"/run/sqfscorpus/distinct-{case}-{os.getpid()}")
            try:
                first, made = execute(design_of(v, "squashfs-x"), work)
                old = old or seen(img, img.with_suffix(".first") if u["edits"] else None)
                new = seen(made, first if u["edits"] else None)
                worse = [r for r, n in old[3].items() if new[3].get(r, 0) < n]
                if not old[0] <= new[0] or old[1:3] != new[1:3] or worse:
                    why.append(f"{'sizes' if moves else 'data'}: " + (f"{old[0]} held, {new[0]} now" if not old[0] <= new[0] else f"{old[1:3]} {new[1:3]}" if old[1:3] != new[1:3] else f"no longer shown by {worse}"))
                    continue
                for a, b in ((made, img), (first, img.with_suffix(".first"))):
                    if b.exists():
                        shutil.copyfile(a, b)
                u.update(source=v["source"], content=v["content"], bytes=made.stat().st_size, distinct="files that say their names, and sizes that differ" if moves else "files that say their names")
                out.append(f"{img.name}\tDISTINCT {'sizes' if moves else 'data'}")
                break
            except Exception as e:
                why.append(f"{type(e).__name__}: {str(e)[:150]}")
            finally:
                shutil.rmtree(work, ignore_errors=True)
        else:
            if why:
                out.append(f"{img.name}\tkept: " + "; ".join(why))
    f.write_text(json.dumps(rec, ensure_ascii=True, indent=1), encoding="utf-8", newline="\n")
    return out


def one_time():
    """An image whose files have the volume's time: where a reader that gives them that time is right"""
    img = WORK / "img" / "PLAIN-TIME.0.sqfs"
    if not img.exists():
        with tempfile.TemporaryDirectory(dir="/run") as d:
            Path(d, "f").write_text("one time\n", encoding="ascii")
            subprocess.run(["mksquashfs", d, img, "-noappend", "-quiet", "-no-progress", "-mkfs-time", "1700000000", "-all-time", "1700000000"], check=True, stdout=subprocess.DEVNULL)
    img = WORK / "img" / "PLAIN-PACKED.0.sqfs"
    if not img.exists():                                       # and one without a metadata block that is stored as it is
        with tempfile.TemporaryDirectory(dir="/run") as d:
            subprocess.run(["mksquashfs", d, img, "-noappend", "-quiet", "-no-progress", "-mkfs-time", "1700000000",
                            *(x for k in range(64) for x in ("-p", f"fifo{k:02d} I 1000000000 644 {k} {k} f"))], check=True, stdout=subprocess.DEVNULL)


def surveyed():
    """{case: its survey record}"""
    return {f.stem: json.loads(f.read_text(encoding="utf-8")) for f in sorted((f for f in WORK.glob("SQUASHFS-*.json") if "." not in f.stem))}


def good(rec):
    return bool(rec["units"]) and all(u.get("same") == "same" for u in rec["units"])


def records():
    lines = (CATALOG / "cases.jsonl").read_text(encoding="utf-8").splitlines()
    return {c["id"]: c for c in map(json.loads, lines) if c["status"] != "retired"}


def shows():
    out = {}
    for x in (CATALOG / "case-shows.tsv").read_text(encoding="utf-8").splitlines()[1:]:
        c = x.split("\t")
        out["SQUASHFS-" + c[0]] = c[1]
    return out


SAYS = {"lost": '"view": "present", "dump": "no inode of this path or number"', "more": '"view": "not shown", "dump": "present"'}


def told_gone(key, base, img):
    """What the design accepts of a break: the reader's word where it is not one of the record's, and the files whose data the driver no longer
    gives, or not all of, without an error (as its model has it: a listing that ends early, another size)"""
    import breaks
    b, out = breaks.BREAKS[key], []
    if "word" in b:
        out.append({"text": f"reader word of SQUASHFS-INV-{key[0]}: {b['word']}", "reason": "Linux logs the fault and goes on: what the call gave before it is all that the user gets"})
    out += [{"text": SAYS[x], "reason": why} for x, why in (("lost", b.get("dump_lost")), ("more", b.get("dump_more"))) if why]
    had, has = wrongreaders.look(base, wrongreaders.Right), wrongreaders.look(img, wrongreaders.Right)
    if not has:
        return out
    gone = {p: "the listing no longer gives this name" if p not in has else "the break gives it another size" if has[p].get("size") != x["size"] else "the break leads Linux to other data"
            for p, x in had.items() if x.get("type") == "file" and x["size"] and not has.get(p, {}).get("errors") and has.get(p, {}).get("content") != x.get("content")}
    whole = {}
    for p in gone:
        whole.setdefault(p.rpartition("/")[0], []).append(p)
    for folder, those in sorted(whole.items()):
        n = sum(p.rpartition("/")[0] == folder and x.get("type") == "file" for p, x in had.items())
        if folder and len(those) == n and n > 3:
            out.append({"text": f"content of {folder}/", "reason": gone[those[0]]})
        else:
            out += [{"text": f"content of {p}" + (" at" if "other data" in gone[p] else ":"), "reason": gone[p]} for p in sorted(those)]
    return out


def edits_of(key):
    """The edits of a break; those that a function gives are worked out on the volume before them, once"""
    import breaks
    b = breaks.BREAKS[key]
    if callable(b["edits"]):
        name, work = f"{key[0]}-b{key[1]}", Path(f"/run/sqfscorpus/design.plain.{os.getpid()}")
        f, b["edits"] = b["edits"], []
        try:
            _, made = execute(break_design(key), work)
            b["edits"] = f(breaks.Volume(made))
        except AssertionError as e:
            raise R.CannotConvert(f"{name}: no room or not where it should be: {e}") from None
        finally:
            shutil.rmtree(work, ignore_errors=True)
            if not b["edits"]:
                b["edits"] = f
    return b["edits"]


def break_design(key, only=None):
    """The design of a break of breaks.py; `only`: with its first edits, 0 for the unbroken volume"""
    import breaks
    rule, n = key
    b, case = breaks.BREAKS[key], f"SQUASHFS-INV-{rule}"
    slug = f"squashfs-inv-{rule.lower()}" + (f"-b{n}" if n else "")
    made = edits_of(key)
    edits = made if only is None else made[:only]
    text = invariants()[case]["rule"]
    source = [["$OPS", "times", "$SRC", "1000000000"]]
    content = {**told_content(b["source"]), **b.get("content", {})}
    return {"slug": slug, "purpose": f"Break of {case} ({text}): " + "; ".join(" ".join(e)[:200] for e in made) + (f". {b['note']}" if b["note"] else ""),
            "seed": R.SEED, "configuration": {"size": "none", "format": ["mksquashfs", "$SRC", "$IMG", "-mkfs-time", "1700000000", "-noappend", *b["format"]]},
            "source": tagged(b["source"] + source, case),
            **({"steps": tagged([["$SQFSEDIT", "$IMG", *e] for e in edits], case)} if edits else {}),
            **({"content": content} if content else {}),
            "shows": {case: b["shows"]}, **({"accepted": b["accept"]} if b.get("accept") else {})}   # told_gone, and what the entry says itself


def told_content(source):
    """{path: ranges} of the files that `$OPS data`, `files` and `numbered` steps write, for a tree made by hand"""
    import ops
    out = {}

    def literal(at, data):
        return {"offset": at, "length": len(data), "kind": "other", "what": "bytes the design writes out", "sha256": hashlib.sha256(data).hexdigest()}
    for s in source:
        if s[0] != "$OPS":
            continue
        cmd, a = s[1], s[2:]
        path = lambda p: "/" + p.removeprefix("$SRC").strip("/")  # noqa: E731
        if cmd == "data":
            ranges, end = [], 0

            def zeros(to):
                if to > end:
                    ranges.append({"offset": end, "length": to - end, "kind": "zero"})
            for x in a[2:]:
                at, _, text = x.partition("=")
                zeros(int(at))
                m = re.fullmatch(r"([12]):(\d+):(\d+):(.*)", text)
                ranges.append({"offset": int(at), "length": int(m[3]), "kind": "content", "stream": int(m[1]), "seed": R.SEED, "identity": "/" + m[4],
                               **({"at": int(m[2])} if m[2] != at else {})} if m else literal(int(at), ops.data_of([text])))
                end = ranges[-1]["offset"] + ranges[-1]["length"]
            zeros(int(a[1]))
            out[path(a[0])] = ranges
        elif cmd == "files":
            for n in ops.names(a[2:]):
                data = ops.data_of([a[1]] if a[1] else [])
                out[path(f"{a[0]}/{n}")] = [literal(0, data)] if data else []
        elif cmd == "numbered" and a[4] and a[4][:1] != "@":            # `named` and @: phase2.py content_steps says what they write
            for k in range(int(a[2])):
                n = int(a[1]) + k
                out[path(f"{a[0]}/" + a[3].replace("{n}", str(n).zfill(len(a[1]))))] = [literal(0, str(n).encode().join(map(bytes.fromhex, a[4].split("{n}"))))]
    return out


def invariants():
    return {x["id"]: x for x in map(json.loads, (CATALOG / "invariants.jsonl").read_text(encoding="utf-8").splitlines())}


def broken(only):
    """Tries the breaks of breaks.py: the volume before the edit is sound, the reader agrees on it, and on the broken one it gives other
    data where the driver gives an error; `breaks/ID.sqfs` and `.base` keep the images"""
    import breaks
    out, bad = WORK / "breaks", 0
    out.mkdir(exist_ok=True)
    for key, b in breaks.BREAKS.items():
        name = f"{key[0]}-b{key[1]}"
        if only and name not in only and key[0] not in only:
            continue
        work = Path(f"/run/sqfscorpus/design.break.{os.getpid()}")
        base, img = out / f"{name}.base", out / f"{name}.sqfs"
        try:
            edits = edits_of(key)
            _, made = execute(break_design(key, len(edits) - b.get("last", 1)), work)
            shutil.copyfile(made, base)
            _, made = execute(break_design(key), work)
            shutil.copyfile(made, img)
        except (Exception, SystemExit) as e:
            bad += 1
            print(f"{name}\tFAILS\t{type(e).__name__} {str(e)[-300:]}", flush=True)
            continue
        finally:
            shutil.rmtree(work, ignore_errors=True)
        word, why = wrongreaders.predict(img)
        acts = [x for x in as_list(invariants()[f"SQUASHFS-INV-{key[0]}"]["expected"]["reader"]) if x.get("element", key[1]) == key[1]]
        acts = [x for x in acts if x["path"] == "read"] or acts
        wants = sorted({"reads-as-valid" if x["action"] == "not-detected" else x["action"] for x in acts})
        plain, faults = wrongreaders.predict(base), []
        if plain[0] != "reads-as-valid":
            faults.append(f"the unbroken volume: {plain}")
        if word not in ([b["word"]] if "word" in b else wants):
            faults.append(f"expected {wants}")
        got, where = "", ""
        if b["reader"]:
            cls = wrongreaders.readers()[b["reader"]]
            right, wrong, before = wrongreaders.look(img, wrongreaders.Right), wrongreaders.look(img, cls), wrongreaders.look(base, wrongreaders.Right)
            got, where = wrongreaders.verdict(right, wrong, before)
            if not wrongreaders.agrees(b["reader"], [base]):
                faults.append("the reader is wrong on the unbroken volume")
            if got != (wrongreaders.REFUSES if b.get("gives") else wrongreaders.OTHER):
                faults.append("weak")
        bad += bool(faults)
        b["accept"] = [*b.get("accept", []), *told_gone(key, base, img)]
        if not faults:
            made_break(key, b, base, word, got or "no reader", where or b["shows"].removeprefix("judged: ").removeprefix(breaks.NOTHING))
        print(f"{name}\t{'BAD: ' + '; '.join(faults) if faults else 'ok'}\t{word} ({why[:90]})\t{b['reader']}: {got}: {where}\t{img.stat().st_size}", flush=True)
    return 1 if bad else 0


def made_break(key, b, base, word, got, where):
    """Its design, and its lines in break-shows.tsv and break-plan.tsv"""
    name, slug = f"{key[0]}-b{key[1]}", break_design(key)["slug"]
    f = CATALOG / "designs" / f"{slug}.json"
    text = json.dumps(break_design(key), ensure_ascii=False, indent=1) + "\n"
    if not f.is_file():
        f.parent.mkdir(exist_ok=True)
        f.write_text(text, encoding="utf-8", newline="\n")
    elif f.read_text(encoding="utf-8") != text:
        print(f"{name}\tthe design that is there differs and is kept: {f.name}")
    told = f"{b['check']}; {got}: {where}".encode("ascii", "backslashreplace").decode()
    told = re.sub(r"[\x00-\x1f\x7f]", lambda m: " " if m[0] == "\t" else f"\\x{ord(m[0]):02x}", told)
    for path, head, row in ((CATALOG / "break-shows.tsv", "break\tshows\taccept\treader", [name, b["shows"], "; ".join(x["text"] for x in b["accept"])[:200], b["reader"]]),
                            (CATALOG / "break-plan.tsv", "break\thome\tbase\tlinux\tnote",
                             [f"SQUASHFS-INV-{name}", slug, hashlib.sha256(base.read_bytes()).hexdigest()[:8], word, f"{told}" + (f". {b['note']}" if b["note"] else "")])):
        rows = {x.split("\t")[0]: x for x in path.read_text(encoding="utf-8").splitlines()[1:]} if path.is_file() else {}
        rows[row[0]] = "\t".join(row)
        path.write_text("\n".join([head, *(rows[k] for k in sorted(rows))]) + "\n", encoding="utf-8", newline="\n")


def stored(slug):
    """[(fixture, case, reader, verdict, where)] of a built fixture: what each named reader makes of the image in the store, as `proofs` has it"""
    import fixturelib as fl
    out, design = [], json.loads((CATALOG / "designs" / f"{slug}.json").read_text(encoding="utf-8"))
    cases = sorted({c for k in ("source", "steps") for s in design.get(k) or [] for c in s.get("case") or []})
    with tempfile.TemporaryDirectory(prefix="sqstored.", dir=os.environ.get("CORPUS_UNPACK_DIR")) as d:
        for f in fl.kept_files(fl.image_dir("squashfs"), f"{slug}-img*.vhdx"):
            raw, named = fl.unpack_image(f, Path(d) / "raw"), wrongreaders.named(slug)
            out += [(slug, c, "-", "judged" if (design["shows"].get(c) or "").startswith("judged: ") else "no reader named", "") for c in cases if not named.get(c)]
            out += [(slug, *x) for x in wrongreaders.proofs(raw, cases, slug, phase2.unbroken(design))]
    return out or [(slug, "-", "-", "NOT IN THE STORE", "")]


def counted(rows):
    """The lines that say what the images prove, by case and by break: the strongest verdict of a case's named readers over its images. Only a reader
    with a sibling (reader-siblings.tsv) makes a case proven; the others are `reader named, no sibling`"""
    near = {tuple(x.split("\t")[:2]) for x in (CATALOG / "reader-siblings.tsv").read_text(encoding="utf-8").splitlines()[1:] if not x.endswith("\tNO SIBLING")}
    kinds = ["other data", "silent zeros", "an error at a wrong place", "too strict"]
    best = {"breaks": {}, "cases": {}, "reader named, no sibling": {}}
    for slug, case, reader, verdict, where in rows:
        kind = verdict if verdict != wrongreaders.REFUSES else kinds[2] if where.startswith(kinds[2]) else kinds[3]
        rank = kinds.index(kind) if kind in kinds else 10 if verdict == "judged" else 9 if reader == "-" else 8
        part = "breaks" if "-inv-" in slug else "cases" if (case.removeprefix("SQUASHFS-"), reader) in near else "reader named, no sibling"
        key = slug if part == "breaks" else case
        best[part][key] = min(rank, best[part].get(key, 10))
    proven = {c for c, n in best["cases"].items() if n < 8}
    best["reader named, no sibling"] = {c: n for c, n in best["reader named, no sibling"].items() if c not in proven}
    best["cases"] = {c: n for c, n in best["cases"].items() if c in proven}
    out = []
    for part, got in best.items():
        n = collections.Counter(got.values())
        out.append(f"{part}: {sum(v for k, v in n.items() if k < 8)}: " + ", ".join(f"{n[k]} {x}" for k, x in enumerate(kinds)) + (f"; {n[8]} not shown" if n[8] else "") + (f"; {n[9]} name no reader" if n[9] else "") + (f"; {n[10]} judged" if n[10] else ""))
    return out


def as_linux(slug):
    """(slug, [difference]) of the driver's model, reading the stored image, and the view, which is what Linux gave: the proofs hold as far as these agree"""
    import datetime

    import fixturelib as fl
    import tally_squashfs as T

    class Whole(wrongreaders.Right):
        """Gives the data itself, and the values' hashes as the view has them"""
        def digest(self, data):
            return data

        def shown(self, b):
            return len(b), hashlib.sha256(b).hexdigest()
    view = [json.loads(x) for x in (ROOT / "images" / "squashfs" / f"{slug}.view.jsonl").read_text(encoding="utf-8").split("\n") if x]
    volume, lines, out = view[0]["volume"], {x["path"]: x for x in view[1:]}, []
    with tempfile.TemporaryDirectory(prefix="sqlinux.", dir=os.environ.get("CORPUS_UNPACK_DIR")) as d:
        f = next(iter(fl.kept_files(fl.image_dir("squashfs"), f"{slug}-img*.vhdx")), None)
        if f is None:
            return slug, ["not in the store"]
        tree = wrongreaders.look(fl.unpack_image(f, Path(d) / "raw"), Whole)
    if not tree or volume.get("state") == "refused":
        return slug, [] if not tree and volume.get("state") == "refused" else [f"the model {'mounts' if tree else 'refuses'}, Linux {'refuses' if tree else 'mounts'}"]
    tree = {T.text_raw(os.fsencode(p)): x for p, x in tree.items() if p}
    out += [f"{p}: only Linux gives it" for p in sorted(set(lines) - set(tree))] + [f"{p}: only the model gives it" for p in sorted(set(tree) - set(lines))]
    for p in sorted(set(lines) & set(tree)):
        v, m = lines[p], tree[p]
        fails = {k.partition(":")[0]: x for k, x in (v.get("errors") or {}).items() if x not in ("ENOTSUP", "ENODATA")}
        mine = {k: x for k, x in m["errors"]} | {"getxattr": x for x in (m.get("xattrs") or {}).values() if isinstance(x, str)}
        names = {"content": "read", "target": "readlink", "xattrs": "listxattr"}
        mine = {names.get(k, k): x for k, x in mine.items()}
        if fails != mine:
            out.append(f"{p}: errors {mine} in the model, {fails} in Linux")
        if "mode" not in m or v.get("mode_octal") is None:
            continue
        told = {"mode": int(v["mode_octal"], 8) & 0o7777, "uid": v["owner"]["uid"], "gid": v["owner"]["gid"], "nlink": v["nlink"], "size": v["size"],
                "number": v["object"], "blocks": v["squashfs:blocks"], "mtime": v["mtime"][:19]}
        ours = {**{k: m[k] for k in told}, "mode": m["mode"] & 0o7777,
                "mtime": (datetime.datetime(1970, 1, 1) + datetime.timedelta(seconds=m["mtime"])).isoformat() if isinstance(m["mtime"], int) else m["mtime"]}
        if v["target"] is not None and isinstance(m.get("target"), bytes):
            told["target"], ours["target"] = v["target"], T.text_raw(m["target"])
        if not fails:
            told["xattrs"] = sorted([k, x["bytes"], x["sha256"]] for k, x in (v["xattrs"] or {}).items() if x)
            ours["xattrs"] = sorted([T.text_raw(k), *x] for k, x in (m.get("xattrs") or {}).items() if not isinstance(x, str))
            if v["content"] and m["size"] <= 64 << 20:
                data = bytearray(m["size"])
                for at, x in m.get("content") or []:
                    data[at:at + len(x)] = x
                h, pos = hashlib.sha256(), 0                   # the view's hash leaves the holes out
                for at, n in [(x["offset"], x["length"]) if isinstance(x, dict) else x for x in v["content"]["holes"]] + [(m["size"], 0)]:
                    h.update(data[pos:at])
                    if any(data[at:at + n]):
                        out.append(f"{p}: data in the model at {at}, a hole in Linux")
                    pos = at + n
                told["content"], ours["content"] = v["content"]["sha256"], h.hexdigest()
        out += [f"{p}: {k}: {str(ours[k])[:80]} in the model, {str(told[k])[:80]} in Linux" for k in told if ours[k] != told[k]]
    return slug, out


def readmes(only):
    """The purpose in the readme of each built fixture, from its design: the form, what a careless reader makes of it, and what our reader with
    that mistake gave on the image (survey/store.tsv, `store`)"""
    got, n = collections.defaultdict(list), 0
    for x in (WORK / "store.tsv").read_text(encoding="utf-8").splitlines():
        slug, case, reader, verdict, where = (x.split("\t") + [""] * 5)[:5]
        got[slug, case].append((reader, verdict, where))
    for p in sorted((ROOT / "images" / "squashfs").glob("*.readme.md")):
        slug = p.name.removesuffix(".readme.md")
        text = p.read_text(encoding="utf-8")
        if only and slug not in only:
            continue
        head = re.match(r"# .*\n\n\*\*Facts\*\*.*\n\n(\*\*Refused\*\*.*\n\n)?", text)     # what follows is this function's, also when it was filled before
        if not head:
            raise SystemExit(f"{p.name}: no title and facts paragraph at its head")
        d = json.loads((CATALOG / "designs" / f"{slug}.json").read_text(encoding="utf-8"))
        parts = [d["purpose"].rstrip(".") + "."]
        for case, line in d["shows"].items():
            whose = f" of {case}" if len(d["shows"]) > 1 else ""
            if "no reader is named" in line:
                parts.append((f"{case}: " if whose else "") + line[0].upper() + line[1:].rstrip(".") + ".")
                continue
            parts.append(f"A reader with the mistake{whose} {line.rstrip('.')}.")
            shown = [(a, b) for a, b, _ in got[slug, case] if b not in (*wrongreaders.NO_PROOF, "no reader named", "NOT IN THE STORE")]
            if shown:
                parts.append("On this image " + " and ".join(f"`{a}` ({b})" for a, b in shown) + " of `wrongreaders.py` differs from Linux.")
            elif any(a == "-" for a, _, _ in got[slug, case]):
                parts.append("No reader with a mistake is named for it.")
        p.write_text(head[0] + "\n".join(parts) + "\n", encoding="utf-8", newline="\n")
        n += 1
    print(f"{n} readmes filled")
    return 0


def as_list(x):
    return x if isinstance(x, list) else [x]


def with_form(case, units):
    """[(number, unit)] of the units whose image has the form: `check` found its rule to hold there"""
    f = WORK / f"{case}.held"
    has = json.loads(f.read_text(encoding="utf-8")) if f.is_file() else [True] * len(units)
    has = [h and (case, n) not in LEFT_OUT for n, h in enumerate(has)]
    return list(enumerate(u for u, h in zip(units, has) if h))


def merged():
    """{image that a merged disk took the place of: the disk}, of merged.tsv (merge-designs.py)"""
    f = CATALOG / "merged.tsv"
    return {x[3]: x[0] for x in (y.split("\t") for y in f.read_text(encoding="utf-8").splitlines()[1:])} if f.is_file() else {}


def home_slug(case, n):
    return case.lower() + (f"-v{n}" if n else "")


ALIKE = {"squashfs-inode-013": {"/b": "/b"},   # unsquashfs takes /b for a second name of /a, Linux does not
         "squashfs-dir-048": {"/a/f1": "/a/f1", "/b/f1": "/a/f1"}}   # an inode with two folders' names: unsquashfs writes its files twice and leaves them empty
HIDDEN = "the driver ends the listing at the entry it does not take, and gives no name behind it"


def contents_of(slug):
    """(slug, [names that the driver does not list], what goes into it): the surveyed image, unpacked by unsquashfs, against what the
    design's steps and its `content` say. A file with the bytes of another one's stream gets that one's ranges, any other the hash of
    its bytes; a file of the image that the driver's model does not list is null."""
    import content
    import contents
    import tally_squashfs as T
    p = CATALOG / "designs" / f"{slug}.json"
    fx = json.loads(p.read_text(encoding="utf-8"))
    m = re.fullmatch(r"(squashfs-[a-z]+-\d+)(?:-v(\d+))?", slug)
    case = m[1].upper()
    unit = dict(with_form(case, json.loads((WORK / f"{case}.json").read_text(encoding="utf-8"))["units"]))[int(m[2] or 0)]
    img, word = unit["image"], records()[case]["expected"]["reader"]
    if word == "refuses":
        return slug, [], {}
    files, problems = contents.expected([s["argv"] for k in ("source", "steps") for s in fx.get(k) or [] if s.get("argv")], fx, fx["seed"])
    if problems:
        raise SystemExit(f"{slug}: {problems[0]}")
    named = {p for o in T.facts(img)["objects"] for p in [o["path"], *(o.get("squashfs:inode.other_names") or [])] if not p.startswith("<")}
    model = word != "reads-as-valid" or bool(fx.get("steps"))  # a writer's own image hides nothing; the model is slow in a folder of thousands
    tree = wrongreaders.look(img, wrongreaders.Right) if model else None
    hidden = sorted(named - {T.text_raw(os.fsencode(p)) for p in tree}) if model else []
    out, streams = {v: files[f]["ranges"] for v, f in ALIKE.get(slug, {}).items()}, {json.dumps(e["ranges"]): e for e in files.values() if e and e["size"]}
    with tempfile.TemporaryDirectory(prefix="sqcontent.", dir="/run") as d:
        at = ["-o", str(unit["offset"])] if unit["offset"] else []
        tool = envlib_tool()
        subprocess.run([tool, "-q", "-n", "-no-xattrs", *at, "-d", f"{d}/o", img], capture_output=True)
        top = f"{d}/o"
        for here, _, names in os.walk(os.fsencode(top)):
            for name in names:
                q = os.path.join(here, name)
                if os.path.islink(q) or not os.path.isfile(q):
                    continue
                view = os.fsdecode(q[len(top):])
                if view in ALIKE.get(slug, {}):
                    continue
                size, e = os.path.getsize(q), files.get(view)
                if model and view not in tree:
                    out[view] = None
                    continue
                if model and not isinstance(tree[view].get("content"), (list, tuple)):
                    continue                                   # its read fails, and the view says so
                said = e or {"size": size, "ranges": [{"offset": 0, "length": size, "kind": "zero"}] if size else []}
                if not content.file_difference(q, size, said["ranges"]):
                    continue
                tree = tree or wrongreaders.look(img, wrongreaders.Right)
                if tree[view]["size"] != size:                 # unsquashfs writes an inode with two folders' names twice
                    print(f"{slug}: {view}: unsquashfs gives {size} bytes, the driver's model {tree[view]['size']}: say it by hand", flush=True)
                    continue
                same = next((x["ranges"] for x in streams.values() if x["size"] == size and not content.file_difference(q, size, x["ranges"])), None)
                with open(q, "rb") as f:
                    data = f.read() if not same else b""
                out[view] = [] if not size else same or [{"offset": 0, "length": size, "kind": "other", "what": "the bytes that the writer was given",
                                      "sha256": hashlib.sha256(data).hexdigest()}]
        if model:
            out.update({v: None for v, e in files.items() if e and v not in tree})
    return slug, hidden, out


def envlib_tool():
    import envlib
    if envlib.FMT is None:
        envlib.use("squashfs")
    return envlib.tool("unsquashfs")


def told(only):
    """The `content` of the designs completed, and what they accept: names the driver hides"""
    disks = set(merged().values())                             # their content comes from the designs that they are made of
    todo = only or sorted(p.stem for p in (CATALOG / "designs").glob("squashfs-*.json") if "-inv-" not in p.name and p.stem not in disks)
    n = 0
    envlib_tool()
    with ProcessPoolExecutor(JOBS) as ex:
        for slug, hidden, out in ex.map(contents_of, todo, chunksize=4):
            p = CATALOG / "designs" / f"{slug}.json"
            fx = json.loads(p.read_text(encoding="utf-8"))
            (WORK / f"{slug}.content.json").write_text(json.dumps(out), encoding="utf-8")
            if out or hidden:
                fx["content"] = {**fx.get("content", {}), **out}
                n += 1
                print(slug, len(out), f"{len(hidden)} hidden" if hidden else "", ", ".join(sorted(hidden or out)[:3])[:100].encode("ascii", "backslashreplace").decode(), sep="\t", flush=True)
            if hidden:
                fx["accepted"] = [{"text": '"fact": "entry", "view": "not shown", "dump": "present"', "reason": HIDDEN}]
            if slug in ACCEPTED:
                fx["accepted"] = [*(x for x in fx.get("accepted", []) if x["reason"] == HIDDEN), *({"text": t, "reason": why} for t, why in ACCEPTED[slug])]
            p.write_text(json.dumps(fx, ensure_ascii=True, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"{len(todo)} designs, {n} completed")
    return 0


SLOW = {f"squashfs-diridx-{n}": t for n, t in {"010": ". One lookup takes Linux about 18 ms here (half of 65535 index entries read each time), so the view of all names takes longer than the engine's limit: build it with CORPUS_VM_LIMIT=7200", "017": ". One lookup takes Linux about 19 ms here (the listing is read from its third index entry on), so the view of all names takes longer than the engine's limit: build it with CORPUS_VM_LIMIT=7200"}.items()}


def write(only):
    """The designs of the cases that the survey could make. A design that is there already and differs is named and kept: once an image is
    built from it, it is the image's record."""
    got, cases, lines = surveyed(), records(), shows()
    groups = {}
    for case, rec in got.items():
        if case not in cases or not good(rec):
            continue
        for n, u in with_form(case, rec["units"]):
            with open(u["image"], "rb") as f:
                digest = hashlib.file_digest(f, "sha256").hexdigest()
            groups.setdefault((digest, u["offset"]), []).append((case, n, u))
    out, gone = CATALOG / "designs", merged()
    out.mkdir(exist_ok=True)
    made = kept = 0
    for members in groups.values():
        case, n, u = members[0]
        ids = sorted({c for c, _, _ in members})
        if only and not set(ids) & set(only):
            continue
        slug = home_slug(case, n)
        if slug in gone and not only:
            continue                                           # a merged disk holds it; named, its own design is written again
        dumb = [c for c in ids if not lines.get(c)]
        if dumb:
            raise SystemExit(f"case-shows.tsv has no line for {', '.join(dumb)}")
        d = design_of(u, slug)
        for x in [*d["source"], *d.get("steps", [])]:
            x["case"] = ids
        d["purpose"] = "; ".join(f"{c}: {cases[c]['scenario']}" for c in ids) + (f" [{u['variant']}]" if u["variant"] else "") + SLOW.get(slug, "")
        d["shows"] = {c: lines[c] for c in ids}
        text = json.dumps(d, ensure_ascii=True, indent=1) + "\n"
        p = out / f"{slug}.json"
        if p.is_file() and p.read_text(encoding="utf-8") != text:
            print(f"differs, kept: {p.name}")
            kept += 1
        elif not p.is_file():
            p.write_text(text, encoding="utf-8", newline="\n")
            made += 1
        if u["edits"]:
            (WORK / "bases").mkdir(exist_ok=True)
            shutil.copyfile(Path(u["image"]).with_suffix(".first"), WORK / "bases" / f"{slug}.first")
    print(f"{made} designs written, {kept} kept as they were, {len(groups)} images in all")
    return 1 if kept else 0


def why_not(rec):
    if rec is None:
        return "not surveyed"
    return "; ".join(f"route {k}: {v}" for k, v in rec["why"].items()) or "no route"


def lack():
    got = surveyed()
    left = [(c, why_not(got.get(c))) for c in sorted(records()) if c not in got or not good(got[c])]
    for c, w in left:
        print(c, w[:600], sep="\t")
    print(f"{len(left)} cases have no design")
    return 0


def plan():
    """fixture-plan.tsv (id, home, method, note) and fixture-plan.md"""
    got, cases = surveyed(), records()
    designs = [json.loads(p.read_text(encoding="utf-8")) for p in sorted((CATALOG / "designs").glob("squashfs-*.json")) if "-inv-" not in p.name]
    homes, how = {}, {}
    for d in designs:
        for c in d["shows"]:
            homes.setdefault(c, []).append(d["slug"])
        how[d["slug"]] = "field-edit" if d.get("steps") else "older writer" if d.get("writers") else "writer"
    homes = {c: sorted(h, key=lambda x: (len(x), x)) for c, h in homes.items()}   # the image without -v<n> first
    odd = sorted(set(homes) - set(cases))
    if odd:
        raise SystemExit(f"designs name cases that are not live: {', '.join(odd)}")
    rows = []
    for c in sorted(cases):
        h = homes.get(c)
        rows.append((c, h[0], how[h[0]], "also " + ", ".join(h[1:]) if len(h) > 1 else "") if h else (c, "-", "skipped", why_not(got.get(c)).replace("\t", " ")[:300]))
    (CATALOG / "fixture-plan.tsv").write_text("id\thome\tmethod\tnote\n" + "".join("\t".join(r) + "\n" for r in rows), encoding="utf-8", newline="\n")
    placed = [r for r in rows if r[1] != "-"]
    n = collections.Counter(r[2] for r in placed)
    text = ["# SquashFS fixture plan", "", "Generated by `.claude/skills/corpus-squashfs/scripts/make-designs.py plan` from the designs and the converter's survey; do not edit by hand.",
            "Each live case has one home in [fixture-plan.tsv](fixture-plan.tsv). A writer decides the layout of the whole volume in one run, so most cases",
            "have an image of their own; cases whose images are the same byte for byte share one, and a case with variant values has one image for each.",
            "Cases about single files and folders, made with the same options, stand together on a few disks, each in `/cases/<ID>/` ([merged.tsv](merged.tsv)).", "",
            "## Totals", "", f"- **{len(designs)} fixtures** of valid forms; {sum(len(d['shows']) == 1 for d in designs)} hold a single case.",
            f"- **{len(placed)} cases placed**, **{len(rows) - len(placed)} without an image**, {len(rows)} in all.",
            "- Methods: " + ", ".join(f"{k} {v}" for k, v in sorted(n.items())) + ".", "", "## Without an image", "", "| Case | Why |", "|---|---|",
            *(f"| {r[0]} | {r[3].replace('|', chr(92) + '|')} |" for r in rows if r[1] == "-"), ""]
    (CATALOG / "fixture-plan.md").write_text("\n".join(text), encoding="utf-8", newline="\n")
    print(f"{len(designs)} fixtures, {len(placed)} cases placed, {len(rows) - len(placed)} without")
    return 0


def main():
    cmd, args = sys.argv[1] if len(sys.argv) > 1 else "", sys.argv[2:]
    os.nice(max(0, 19 - os.nice(0)))
    B.read_catalog()
    WORK.mkdir(parents=True, exist_ok=True)
    if cmd == "survey":
        todo = args or sorted({k[0] for k in B.LIVE})
        with multiprocessing.get_context("spawn").Pool(JOBS, maxtasksperchild=1) as ex:
            for line in ex.imap(survey, todo):
                print(line, flush=True)
        return 0
    if cmd == "check":
        todo = args or [c for c, x in surveyed().items() if x["units"]]
        one_time()
        lines, seen = [], []
        with ProcessPoolExecutor(JOBS) as ex:                     # no max_tasks_per_child: Python 3.12 can hang when it replaces a worker
            for got in ex.map(checked, todo):
                for x in got:
                    if x[2].startswith(("proof: ", "control")):
                        seen.append("\t".join(x))
                        continue
                    lines.append("\t".join(x))
                    print(lines[-1].encode("utf-8", "backslashreplace").decode(), flush=True)
        (WORK / "proofs.tsv").write_text("\n".join(seen) + "\n", encoding="utf-8", errors="backslashreplace", newline="\n")
        (WORK / "check.tsv").write_text("\n".join(lines) + "\n", encoding="utf-8", errors="backslashreplace", newline="\n")
        print(f"{len(todo)} cases, {len({x.split(chr(9))[0] for x in lines})} with a finding")
        return 1 if lines else 0
    if cmd == "sibling":
        def done(case):                                        # a reader that has none is looked at again
            f = WORK / f"{case}.sibling.json"
            return f.is_file() and set(json.loads(f.read_text(encoding="utf-8"))) >= set(wrongreaders.named().get(case, []))
        with multiprocessing.get_context("spawn").Pool(JOBS, maxtasksperchild=1) as ex:
            for got in ex.imap_unordered(siblings, args or [c for c, x in surveyed().items() if x["units"] and good(x) and not done(c)]):
                for x in got:
                    print(x, flush=True)
        return 0
    if cmd == "stronger":
        for case in args or sorted({c for c, _ in STRONGER}):
            print(*stronger(case), sep="\n", flush=True)
        return 0
    if cmd == "distinct":
        for case in args or [c for c, x in surveyed().items() if x["units"] and good(x)]:
            for x in told_apart(case):
                print(x, flush=True)
        return 0
    if cmd == "lighter":
        todo = args or sorted(c for c, x in surveyed().items() if any(u["bytes"] > 100000 and Path(u["image"]).is_file() for u in x["units"]))
        with multiprocessing.get_context("spawn").Pool(JOBS, maxtasksperchild=1) as ex:
            for got in ex.imap(lighter, todo):
                for x in got:
                    print(x, flush=True)
        return 0
    if cmd == "linux":
        todo, seen = args or sorted(p.name.removesuffix(".view.jsonl") for p in (ROOT / "images" / "squashfs").glob("*.view.jsonl")), set()
        with ProcessPoolExecutor(JOBS) as ex:
            for slug, got in ex.map(as_linux, todo):
                seen |= {(slug, re.sub(r"[\x00-\x1f\x7f]", lambda m: f"\\x{ord(m[0]):02x}", x.encode("ascii", "backslashreplace").decode())[:300]) for x in got}
        table = CATALOG / "linux-differs.tsv"                  # image, difference, why, who is right: each one looked into
        known = {tuple(x.split("\t")[:2]) for x in table.read_text(encoding="utf-8").split("\n")[1:-1]} if table.is_file() else set()
        for x in sorted(seen - known):
            print(*x, sep="\t")
        gone = {x for x in known - seen if x[0] in todo}
        for x in sorted(gone):
            print("no longer so", *x, sep="\t")
        print(f"{len(todo)} fixtures, {len(seen & known)} known differences between the model and Linux, {len(seen - known)} new, {len(gone)} gone")
        return 1 if seen - known or gone else 0
    if cmd == "store":                                         # the closing check: every image that is there, or those named
        todo = args or sorted(p.name.removesuffix(".manifest.json") for p in (ROOT / "images" / "squashfs").glob("*.manifest.json"))
        rows, weak = [], []
        with ProcessPoolExecutor(JOBS) as ex:
            for got in ex.map(stored, todo):
                rows += got
                shown = {c for _, c, _, v, _ in got if v not in (*wrongreaders.NO_PROOF, "NOT IN THE STORE")}
                weak += [x for x in got if x[1] not in shown and x[0] not in wrongreaders.NOBODY]
        (WORK / "store.tsv").write_text("".join("\t".join(map(str, x)) + "\n" for x in rows), encoding="utf-8", errors="backslashreplace", newline="\n")
        print(*("\t".join(map(str, x))[:300].encode("ascii", "backslashreplace").decode() for x in weak), *counted(rows), sep="\n")
        if not args:                                           # what expect.py goes by
            (CATALOG / "image-proofs.tsv").write_text("fixture\tcase\treader\tverdict\n" + "".join("\t".join(x[:4]) + "\n" for x in rows), encoding="utf-8", newline="\n")
        print(f"{len(todo)} fixtures, {len(weak)} findings")
        return 1 if weak else 0
    if cmd == "breaks":
        return broken(args)
    if cmd == "write":
        return write(args)
    if cmd == "readmes":
        return readmes(args)
    if cmd == "content":
        return told(args)
    if cmd in ("plan", "lack") and not args:
        return {"plan": plan, "lack": lack}[cmd]()
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())
