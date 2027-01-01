#!/usr/bin/env python3
"""Whether an image shows a careless reader's mistake: isoread.py's reader reads it right, and the same reader with the one mistake that the design's `shows` names must give something
else that a user sees: a name, a kind, a size, data, a target, an owner, a time, an identifier or date of the volume, a boot entry, or no volume.

    wrongreaders.py [SLUG|PATTERN* ...] [--jobs N]     the stored images; `--write` puts their lines into catalog/iso9660/proof-kinds.tsv, the other images' stay
    wrongreaders.py --raw SLUG IMAGE                   the same for a raw image of a design, as make-designs.py try leaves it
    wrongreaders.py --proven                           after expect.py: rows `proven` in expect.tsv for the cases that expect.py leaves unproven because the answer differs from Linux's
                                                       listing or is a lenient one, where a wrong reader gives other data than that answer; run expect.py again
    wrongreaders.py --show MISTAKE                     the changed lines of the source

mistakes.py has the readers and the table of the cases that each is for. The kinds in proof-kinds.tsv (image, case, mistake, kind, shows):
  other data, too strict   proven: the wrong reader gives something else, or fails where the right one reads
  silent                   it gives nothing or zeros in place of data, or leaves an object out, with no error
  does not end             it goes round for ever
  gate                     a right reader refuses or fails, and the wrong one gives what the unbroken disc holds
  choice                   the wrong reader's answer is a strict or a lenient reader's right one too (expect.tsv)
  no sibling               it differs on the sibling as well, so the difference says nothing of the case
  nothing differs, judged  no difference; or no reader of this kind can be named, with the reason in `shows`
A broken image is held against both right answers: the strict one, the word and the places of its rows in expect.tsv, and the lenient one, the values as isoread.py has them, where the rows
have `lenient`. The sibling is the disc before the break, made anew from the design; for a valid form the disc before its edits when it reads as a volume, or the image that the mistake names.
In WSL as root, from the repository root. Exit 1 when an aimed case has no line in the table, or an image is stale. Python 3.10+."""
import argparse
import csv
import fnmatch
import hashlib
import importlib.util
import json
import sys
import tempfile
import types
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
sys.path[:0] = [str(HERE), str(REPO / "tools" / "corpus" / "phase2"), str(REPO / "tools" / "corpus" / "common")]
import fixturelib as fl  # noqa: E402  (it sets the memory limit)
import finished  # noqa: E402
import mistakes  # noqa: E402
import records  # noqa: E402
import tally_iso9660 as ti  # noqa: E402
spec = importlib.util.spec_from_file_location("make_designs", HERE / "make-designs.py")
md = importlib.util.module_from_spec(spec)
spec.loader.exec_module(md)

CATALOG = REPO / "catalog" / "iso9660"
TAIL = "-img0.vhdx"
HEAD = ["image", "case", "mistake", "kind", "shows"]
ORDER = ("other data", "too strict", "silent", "does not end", "gate", "choice", "judged", "no sibling", "nothing differs")
PAGE = 4096
NOW = 1_700_000_000                                            # times of the day of the build lie behind it, those of the designs before it


def unfit(slug):
    """What speaks against reading a stored fixture, or None: texts and tables are no change of the disc."""
    why = finished.why_not(slug)
    if not why or not why.startswith("changed since: "):
        return why
    left = [f for f in why[len("changed since: "):].split(", ") if f.endswith(".vhdx")]
    return f"changed since: {', '.join(left)}" if left else None


def load(name=None):
    x = types.ModuleType("isoread_" + (name or "right").replace("-", "_"))
    x.__dict__.update(Endless=mistakes.Endless, Refused=mistakes.Refused)
    exec(compile(mistakes.source(name), f"isoread.py ({name})", "exec"), x.__dict__)
    return x


def pieces(parts):
    """{place: sum} of the 512-byte pieces that are not zero."""
    out, at, rest = {}, 0, b""
    for b in parts:
        if isinstance(b, int):
            b = bytes(b) if b < 1 << 20 or len(rest) else b
        if isinstance(b, int) or not rest and not any(b) and len(b) % 512 == 0:
            n = b if isinstance(b, int) else len(b)
            at += n - n % 512
            rest = bytes(n % 512)
            continue
        rest += b
        cut = len(rest) - len(rest) % 512
        for i in range(0, cut, 512):
            if any(rest[i:i + 512]):
                out[at + i] = hashlib.sha256(rest[i:i + 512]).digest()[:8]
        at, rest = at + cut, rest[cut:]
    if any(rest):
        out[at] = hashlib.sha256(rest).digest()[:8]
    return out


def everything(img, start, name=None):
    """{"refused": why}, {"endless": True}, or {"info": {...}, "tree": {path: {...}}, "boot": [...]} of what the reader shows."""
    x = load(name)
    try:
        d = x.opened(str(img), start)
        t, tree = d.tree(), {}
        for p, n in t.listing().items():
            a = t.attributes(n)
            y = {k: a[k] for k in ("type", "mode", "uid", "gid", "nlink", "mtime", "target", "rdev")}
            y.update(size=None, data=None, times=tuple(sorted((k, v) for k, v in a["times"].items() if v)), fails="component" if a.get("cut") else n.error)
            if a["type"] == "file" and not y["fails"]:
                y["size"] = t.size(n)
                try:
                    y["data"] = pieces(t.content(n))
                except ValueError as e:
                    y["fails"] = str(e)
            tree[x.text(p.encode("utf-8", "surrogateescape")) if not x.has_lone(p) else p.encode("utf-8", "backslashreplace").decode()] = y
        boot = x.boots(d)
        for e in boot if isinstance(boot, list) else []:
            o, n = e.pop("image")
            e["data"] = None if e["fails"] else pieces(d.at(o + k, min(1 << 20, n - k)) for k in range(0, min(n, max(0, d.n - o)), 1 << 20))
        return {"info": x.info(d), "tree": tree, "boot": boot}
    except mistakes.Endless:
        return {"endless": True}
    except mistakes.Refused as e:
        return {"refused": str(e)}
    except (ArithmeticError, LookupError, ValueError, TypeError, AttributeError, OSError, RecursionError, MemoryError) as e:
        return {"refused": f"{type(e).__name__}: {e}"[:160]}


# ---- what is right on a broken disc

def rows(path):
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE))


def broken(slug):
    """Whether the image is that of a broken case."""
    r = records.load().get(slug.upper())
    return bool(r) and records.broken(r)


def answer(slug, case):
    """{"result": word, "paths": [...], "boot": True or [number], "lenient": bool} of a broken image's rows in expect.tsv; None for a valid one."""
    if not broken(slug):
        return None
    a = {r["key"]: r["value"] for r in rows(CATALOG / "expect.tsv") if r["fixture"] == slug and r["case"] == case}
    return {"result": a.get("result", "reads-as-valid"), "paths": json.loads(a.get("paths", "[]")), "boot": json.loads(a.get("boot", "null")), "lenient": "lenient" in a}


def as_right(o, a):
    """What the reader shows, with the failures that a strict and a lenient reader have alike."""
    if a is None or a["lenient"] or "tree" not in o or a["result"] == "reads-as-valid":
        return o
    if a["result"] == "refuses":
        return {"refused": "as expect.tsv says"}
    if a["boot"] is True:
        return {**o, "boot": {"fails": "as expect.tsv says"}}
    if a["boot"]:
        return {**o, "boot": [{**e, "data": None, "fails": "as expect.tsv says"} if k in a["boot"] else e for k, e in enumerate(o["boot"])]}
    return {**o, "tree": {p: {**x, "size": None, "data": None, "fails": "as expect.tsv says"} if p in a["paths"] else x for p, x in o["tree"].items()}}


def covers(p, q):
    return p == q or q.startswith(p.rstrip("/") + "/")


def strict_too(d, wrong, a):
    """Whether what the wrong reader does is a strict reader's answer: it ends with an error at the fault, or, on a disc that is nothing but the fault, above it."""
    if a is None or a["result"] == "reads-as-valid" or "endless" in wrong:
        return False
    if "refused" in wrong:
        return a["boot"] is None
    if a["boot"] is not None:
        if any(p[0] != "<" for p in d):
            return False
        return isinstance(wrong["boot"], dict) or all(w and w["fails"] for _, w in d.values())
    return a["result"] == "error-on-access" and all(w and w["fails"] and any(covers(p, q) or covers(q, p) for q in a["paths"]) or w is None and lost(wrong, p) for p, (_, w) in d.items())


# ---- the comparison

def alike(a, b):
    """Whether two objects are one to a user; what an error says is no difference."""
    if a is None or b is None:
        return a is b
    a, b = ({**x, "fails": bool(x["fails"])} for x in (a, b))
    return a == b or a["fails"] and b["fails"] and {**a, "size": 0, "data": 0} == {**b, "size": 0, "data": 0}


def numbered(o):
    b = o["boot"]
    return {f"<{k}>": e for k, e in enumerate(b)} if isinstance(b, list) else {"<catalog>": b}


def differences(a, b):
    """{place: (right, wrong)}: a path, <the number of a boot entry>, or `info <identifier>`."""
    if "tree" not in a or "tree" not in b:
        return {} if "refused" in a and "refused" in b else {"volume": (a, b)}
    out = {f"info {k}": (a["info"][k], b["info"][k]) for k in a["info"] if a["info"][k] != b["info"][k]}
    for x, y in ((a["tree"], b["tree"]), (numbered(a), numbered(b))):
        out.update({p: (x.get(p), y.get(p)) for p in sorted({*x, *y}) if not alike(x.get(p), y.get(p))})
    return out


def against(base, wrong):
    """The differences from the unbroken disc, which was made at another time."""
    return {p: v for p, v in differences(base, wrong).items() if p[5:] not in ("created", "modified", "effective")}


def held(base, p, b, wrong=None):
    """Whether the unbroken disc shows the object so, a folder with what is in it."""
    if wrong and b and b.get("type") == "dir" and any(covers(p, q) and q not in wrong["tree"] for q in (base or {}).get("tree", {})):
        return False
    a = {**base["tree"], **numbered(base)}.get(p) if base and "tree" in base else None
    drop = {"fails", "times"} if a and (a.get("mtime") or (NOW,))[0] < NOW else {"fails", "mtime", "times"}   # a time that the design gives is no accident
    return a is not None and b is not None and {k: v for k, v in a.items() if k not in drop} == {k: v for k, v in b.items() if k not in drop}


def lost(o, p):
    """Whether a folder above the path fails."""
    return any((o["tree"].get(p[:i] or "/") or {}).get("fails") for i in range(len(p)) if p[i] == "/")


def stem(p):
    """The first letters of a name, which every way to write it has."""
    return "".join(c for c in p.rpartition("/")[2].casefold() if c.isalnum())[:6]


def poorer(a, b):
    """Whether object b has only zeros or nothing where a has something, and else what a has."""
    keys = {k for k in {**a, **b} if a.get(k) != b.get(k)}
    return bool(keys) and keys <= {"data", "size"} and a["data"] is not None and b["data"] is not None and b["data"].items() < a["data"].items()


def kind_of(d, right, wrong, base, a):
    if not d:
        return "gate" if "refused" in right else "choice" if a and a["lenient"] else "nothing differs"
    if "endless" in wrong:
        return "does not end"
    if strict_too(d, wrong, a):
        return "choice"
    if "refused" in wrong:
        return "too strict"
    if "refused" in right:                                     # against the unbroken disc: what is only there or not so is wrong
        if not base or "tree" not in base:
            return "no sibling"
        d = against(base, wrong)
        if not d:
            return "gate"
    kinds = set()
    for p, (x, y) in d.items():
        if p.startswith("info "):
            kinds.add("other data")
        elif y is None:
            beside = {q: v for q, v in wrong["tree"].items() if q not in right.get("tree", {}) and q.rpartition("/")[0] == p.rpartition("/")[0]} if p[0] == "/" else {}
            near = list(beside.values())
            kinds.add("other data" if any(not v["fails"] and v["type"] == x["type"] and v["data"] == x["data"] and stem(q) == stem(p) for q, v in beside.items()) else   # under another name
                      "too strict" if lost(wrong, p) or near and all(v["fails"] for v in near) else "silent")   # it fails, under another name
        elif x is None and p == "<catalog>":                   # the wrong reader calls it damaged
            kinds.add("too strict")
        elif x is None:
            kinds.add("other data" if y.get("data") or y.get("type") in ("dir", "symlink") or p[0] == "<" or y.get("size")
                      or "refused" not in right and base and p not in base.get("tree", {p}) else "silent")   # a name that no disc has is wrong, whatever is behind it
        elif y["fails"] and not x["fails"]:
            kinds.add("too strict")
        elif p == "<catalog>":
            kinds.add("gate" if x["fails"] else "too strict")
        elif x["fails"] and held(base, p, y, wrong if "tree" in wrong else None):
            kinds.add("gate")
        elif poorer(x, y) or x["fails"] and not y.get("data") and y.get("type") != "symlink":
            kinds.add("silent")
        elif x["fails"] and base and "tree" in base and (w := {**base["tree"], **numbered(base)}.get(p)) and w.get("data") and y.get("data") is not None and y["data"].items() <= w["data"].items() and (
                y["mtime"] == w["mtime"] or not w["mtime"] or w["mtime"][0] >= NOW):
            kinds.add("silent")                                # a part of what the unbroken disc holds
        else:
            kinds.add("other data")
    return min(kinds, key=ORDER.index)


def said(d, wrong, base, kind):
    if "endless" in wrong:
        return "goes round for ever"
    if "refused" in wrong:
        return f"no volume: {wrong['refused']}"
    if "volume" in d:
        d = against(base, wrong) if base and "tree" in base else {}
        if not d:
            return "a volume with " + ", ".join(list(wrong["tree"])[1:5])
        gone = [p for p, (a, b) in d.items() if b is None]
        new = [p for p, (a, b) in d.items() if a is None]
        if new or gone:
            return "a volume" + (" with " + ", ".join(new[:3]) if new else "") + (" without " + ", ".join(gone[:3]) if gone else "")
    lone = lambda p: kind_of({p: d[p]}, {"tree": {}}, wrong, base, None)  # noqa: E731
    p = next((p for p in sorted(d, key=lambda p: (p.startswith("info "), None not in d[p])) if lone(p) == kind), next(iter(d)))
    a, b = d[p]
    if b is None or a is None:
        return f"{'no' if b is None else 'shows'} {p}"
    if p.startswith("info "):
        return f"{p[5:]}: {b!r} for {a!r}"
    if bool(a["fails"]) != bool(b["fails"]):
        return f"{p}: fails: {b['fails']}" if b["fails"] else f"{p}: " + (f"target {b['target']!r}" if b.get("target") else f"{b.get('size', b.get('bytes'))} bytes" if b.get("type") != "dir" else "a folder") + ", where the right reader fails"
    keys = [k for k in b if a.get(k) != b.get(k) and k != "fails"]
    k = next((k for k in ("type", "target", "size", "bytes", "data") if k in keys), keys[0])
    return f"{p}: " + ("other data" if k == "data" else f"{k} {b.get(k)} for {a.get(k)}")


def printed(text):
    return "".join(c if c.isprintable() else f"\\x{ord(c):02x}" for c in text)[:200]


# ---- an image

def before(design):
    """The design without its break, or, of a valid form, without its edits; None without one."""
    steps = [dict(s) for s in design.get("steps") or []]
    if broken(design["slug"]):
        del steps[-1:]
    elif any(s["argv"][0] == "$ISOEDIT" for s in steps):
        steps = []
    else:
        return None
    return {**design, "steps": steps}


def unpacked(slug, work):
    return fl.unpack_image(fl.image_dir("iso9660") / (slug + TAIL), Path(work) / f"{slug}.raw")


def judge(slug, img, work):
    """(rows, problems) of a design's image."""
    design = json.loads((CATALOG / "designs" / f"{slug}.json").read_text(encoding="utf-8", errors="surrogateescape"))
    start, out, bad, siblings, rbase, base = ti.start_of(slug), [], [], {}, None, None
    was = before(design)
    if was:
        base = Path(work) / f"{slug}-before.img"
        if why := md.make(was, base):
            return [], [f"{slug}: the disc before its edits: {why}"]
        rbase = everything(base, start)
        if "tree" not in rbase:
            rbase = base = None
    shown = everything(img, start)
    for c in sorted(design.get("shows") or {}):
        a = answer(slug, c)
        right, own = as_right(shown, a), "/" + ti.folder_of(c)
        named = mistakes.of_image(slug, c)
        if not named:
            bad.append(f"{slug}: {c}: no line in mistakes.py")
        for m in named:
            if m not in mistakes.ALL:
                kind, _, why = m.partition(": ")
                out.append((slug, c, "-", kind, why))
                continue
            wrong = everything(img, start, m)
            d = elsewhere = differences(right, wrong)
            own_folder = "tree" in right and "tree" in wrong and own in right["tree"]
            if own_folder:
                d = {p: v for p, v in d.items() if covers(own, p) or p.startswith("info ")} or d
            kind = kind_of(d, right, wrong, rbase, a)
            shows = said(d, wrong, rbase, kind) if d else f"no volume either: {wrong['refused']}" if "refused" in wrong else ""
            if kind not in ("nothing differs", "choice"):
                agree = rbase is not None and not differences(rbase, everything(base, start, m))
                if not agree and a is None:
                    other = mistakes.SIBLING.get(m)
                    if other and other not in siblings:
                        siblings[other] = unpacked(other, work)
                    agree = bool(other) and "tree" in (o := everything(siblings[other], ti.start_of(other))) and not differences(o, everything(siblings[other], ti.start_of(other), m))
                if own_folder and len(elsewhere) > len(d) and m not in mistakes.SIBLING:
                    agree = False
                if not agree:
                    kind = "no sibling"
            out.append((slug, c, m, kind, printed(shows)))
    return out, bad


def one(slug):
    if why := unfit(slug):
        return [], [f"{slug}: stale: {why}"]
    with tempfile.TemporaryDirectory(prefix="iso9660-wrong-", dir="/root") as work:
        try:
            return judge(slug, unpacked(slug, work), work)
        except (Exception, SystemExit) as e:  # noqa: BLE001  one image's trouble is no other's
            return [], [f"{slug}: {type(e).__name__}: {e}"[:400]]


PROVEN = "the careless reader was compared with the answer as it is here"


def proven():
    """The comparison was made with isoread.py's answer, which is the corrected and the lenient one (against-linux.py writes the corrections from it)."""
    kinds = {}
    for r in rows(CATALOG / "proof-kinds.tsv"):
        kinds.setdefault((r["image"], r["case"]), {})[r["kind"]] = r
    path = CATALOG / "expect.tsv"
    lines = path.read_text(encoding="utf-8").splitlines()
    keep = [x for x in lines if not (x.split("\t")[2] == "proven" and PROVEN in x)]
    new = []
    for m in sorted((REPO / "images" / "iso9660").glob("*.manifest.json")):
        slug = m.name[:-len(".manifest.json")]
        for e in (json.loads(m.read_text(encoding="utf-8")).get("expect") or {}).get("cases", []):
            k = kinds.get((slug, e["id"]), {})
            had = any(x.startswith(f"{slug}\t{e['id']}\tproven\t") for x in lines)
            if not had and e.get("unproven") not in ("no-reader", "not-in-view", "choice"):
                continue
            r = k.get("other data") or (k.get("too strict") if had or e.get("unproven") != "choice" else None)
            if r:
                new.append("\t".join([slug, e["id"], "proven", "true", f"{PROVEN}: {r['mistake']}, {r['shows']}"]))
    path.write_text("\n".join([*keep, *new]) + "\n", encoding="utf-8", newline="\n")
    print(f"{len(new)} row(s) `proven`")
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("slugs", nargs="*")
    ap.add_argument("--jobs", type=int, default=6)
    for o in ("--raw", "--show", "--write", "--proven"):
        ap.add_argument(o, action="store_true")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")
    if a.show:
        for n in a.slugs:
            print(f"{n}: {mistakes.ALL[n][0]}")
            for old, new in mistakes.ALL[n][1]:
                print(f"---\n{old}\n+++\n{new}")
        return 0
    if a.proven:
        return proven()
    if a.raw:
        with tempfile.TemporaryDirectory(prefix="iso9660-wrong-", dir="/root") as work:
            out, bad = judge(a.slugs[0], a.slugs[1], work)
        print(*("\t".join(r) for r in out), *bad, sep="\n")
        return 1 if bad else 0
    slugs = [p.name[:-len(TAIL)] for p in fl.kept_files(fl.image_dir("iso9660"), "*" + TAIL)]
    slugs = sorted(s for s in slugs if not a.slugs or any(fnmatch.fnmatch(s, w) for w in a.slugs))
    out, bad = [], []
    with ProcessPoolExecutor(a.jobs) as pool:
        for r, b in pool.map(one, slugs):
            out += r
            bad += b
    for r in out if a.slugs else ():
        print(*r, sep="\t")
    if a.write:
        path, read = CATALOG / "proof-kinds.tsv", {r[0] for r in out}   # an image that could not be read keeps its lines
        old = [tuple(r.values()) for r in rows(path) if r["image"] not in read] if path.is_file() else []
        path.write_text("\n".join("\t".join(r) for r in [HEAD, *sorted([*old, *out])]) + "\n", encoding="utf-8", newline="\n")
    best = {}
    for s, c, _, k, _ in out:
        best[s, c] = min(best.get((s, c), k), k, key=lambda z: ORDER.index(z) if z in ORDER else len(ORDER))
    count = {k: sum(v == k for v in best.values()) for k in sorted(set(best.values()))}
    print(*bad, sep="\n", end="\n" if bad else "")
    print(f"{len(slugs)} image(s), {len(best)} case(s) aimed: " + ", ".join(f"{n} {k}" for k, n in count.items()))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
