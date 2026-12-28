#!/usr/bin/env python3
"""ISO 9660's designs, from the catalog's records (records.py, breaks.py: every broken form) and the tables cases_*.py (the valid ones).

    make-designs.py try [SLUG|PREFIX* ...]   make each image on the host as its design says and hold it: a broken one breaks its rule and what else is said,
                                             and nothing more; a valid one breaks nothing, and each of its case rules holds on an object of its own.
                                             Prints a line for each problem, and writes the design of each image without one (with the content of its files)
    make-designs.py tables                   case-rules.tsv: the lines of the invariants; rule-ok.tsv; pruned.tsv: the breaks without an image
    make-designs.py registry                 rules.md section 8 from phase2.py's REGISTRY
    make-designs.py plan                     fixture-plan.tsv and .md: every case and rule, its image, designed and built or not (planned.tsv: those without a design)
    make-designs.py readmes                  the purpose of each built image's readme that has none yet
    make-designs.py list                     slug, cases
In WSL as root (try). Images stay in /root/iso9660-trial. Python 3.10+, standard library only."""
import collections
import csv
import fnmatch
import hashlib
import importlib
import json
import os
import re
import shutil
import struct
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
COMMON = REPO / "tools" / "corpus" / "common"
sys.path[:0] = [str(HERE), str(REPO / "tools" / "corpus" / "phase2"), str(COMMON)]
import breaks  # noqa: E402
import designlib as dl  # noqa: E402
import isoread  # noqa: E402
import records  # noqa: E402

CATALOG = records.CATALOG
WORK = Path(os.environ.get("CORPUS_WORK_ROOT", "/root")) / "iso9660-trial"
OPT = "/opt/corpus/tools"
PATHS = f"{OPT}/libisoburn-1.5.8.pl02/bin:{OPT}/schilytools-2024-03-21/bin:{OPT}/libarchive-3.8.12/bin"
ENV = {**os.environ, "PATH": PATHS + ":" + os.environ.get("PATH", "") + ":/usr/sbin", "TZ": "UTC", "LC_ALL": "C.UTF-8"}
SUMS = {"ELTORITO-001": "iso9660:boot.sum_wrong"}             # the rules whose broken form leaves a checksum wrong, and the fact that says so


def tables():
    breaks.images()
    for p in sorted(HERE.glob("cases_*.py")):
        importlib.import_module(p.stem).images(dl)
    return dl.IMAGES


# ---- the trial

def run(argv, names, env=None):
    a = []
    for x in argv:
        for k, v in names.items():
            x = x.replace(k, str(v))
        a.append(x)
    head = {"$CONTENT": ["python3", str(COMMON / "content.py")], "$OPS": ["python3", str(HERE / "ops.py")], "$ISOEDIT": ["python3", str(HERE / "isoedit.py")]}.get(a[0], [a[0]])
    if a[0] == "$CONTENT":
        a += ["--stream", "2"]
    r = subprocess.run(head + a[1:], env={**ENV, **(env or {})}, capture_output=True, text=True, errors="replace")
    return f"{a[0]} exit {r.returncode}: {(r.stderr + r.stdout).strip()[-400:]}" if r.returncode else None


def make(d, img):
    """The image of a design, and the one before its edits when it has some; why it failed, or None."""
    src, base = img.with_suffix(".src"), img.with_suffix(".base")
    for p in (src, base, img, img.parent / "other-volume.dd"):
        shutil.rmtree(p, ignore_errors=True) if p.is_dir() else p.unlink(missing_ok=True)
    src.mkdir(parents=True)
    names = {"$OTHER": img.parent / "other-volume.dd", "$SRC": src, "$IMG": img, "$SEED": dl.SEED}
    for s in d["source"] + [{"argv": d["configuration"]["format"], "env": d["configuration"].get("format_env")}]:
        why = run(s["argv"], names, s.get("env"))
        if why:
            return why
    for s in d.get("steps") or []:
        if s["argv"][0] == "$ISOEDIT" and not base.exists():
            subprocess.run(["cp", "--sparse=always", str(img), str(base)], check=True)
        why = run(s["argv"], names)
        if why:
            return why
    return None


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def contents(im, img):
    """The design's `content`: what each file of the listing holds, of the tree that Linux lists, which reads no enhanced one, told by the files of the source tree. A file that holds one of them whole is that one;
    else each piece on the disc is what the image had there before its edits; else its hash is said."""
    import content
    src, base = img.with_suffix(".src"), img.with_suffix(".base")
    given = {}
    for s in im.source:
        if s["argv"][:2] == ["$CONTENT", "write"]:
            a = s["argv"]
            ident = a[a.index("--identity") + 1]
            size = [(0, int(a[a.index("--size") + 1]))] if "--size" in a else content.parse_ranges(a[a.index("--ranges") + 1])
            given[ident] = size
    packed = {s["argv"][2].replace("$SRC", "", 1) for s in im.source if s["argv"][:2] == ["$OPS", "pack"]}
    known = {}                                                 # size and sha256 -> path in the source tree
    for top, _, files in os.walk(src):
        for f in files:
            p = Path(top) / f
            if p.is_file() and not p.is_symlink():
                q = "/" + str(p.relative_to(src))
                known.setdefault((p.stat().st_size, sha(p)), q if q not in packed else None)
                if q in packed:                                # the stored form was made of this file
                    n, h = 0, hashlib.sha256()
                    for b in unpacked(p.read_bytes()):
                        n += len(b)
                        h.update(b)
                    known.setdefault((n, h.hexdigest()), q)

    def told(path, at, ln):
        """The ranges of a part of a source file."""
        out, pos = [], at
        if path not in given:
            b = (src / path[1:]).read_bytes()
            b = (b"".join(unpacked(b)) if path in packed else b)[at:at + ln]
            return [zero(0, ln)] if not any(b) else [{"offset": 0, "length": ln, "kind": "other", "what": "bytes that the tree's step names", "sha256": hashlib.sha256(b).hexdigest()}]
        for o, n in sorted(given[path]):
            a, b = max(o, pos), min(o + n, at + ln)
            if a >= b:
                continue
            if a > pos:
                out.append(zero(pos - at, a - pos))
            out.append({"offset": a - at, "length": b - a, "kind": "content", "stream": 2, "seed": dl.SEED, "identity": path, "at": a})
            pos = b
        return out + ([zero(pos - at, at + ln - pos)] if pos < at + ln else [])

    def zero(o, n):
        return {"offset": o, "length": n, "kind": "zero"}

    blocks = {}
    if base.exists():                                          # where the writer put each source file
        b = isoread.Disc(str(base))
        t = b.tree()
        for p, n in t.listing().items():
            if n.dir or n.error or t.zf(n) or not n.recs[0].size:
                continue
            k = known.get((t.size(n), t.sha(n)))
            pos = 0
            for o, ln in t.pieces(n) if k else []:
                blocks.setdefault(o, (k, pos, ln))
                pos += ln
    d = isoread.Disc(str(img), im.start)
    if d.pvd is None:
        return {}
    kind = "rock-ridge" if d.trees["plain"].rr else "joliet" if "joliet" in d.trees else "plain"
    t, listed, out = d.tree(kind), d.listing(kind), {}
    for p, x in listed.items():
        if x["type"] != "file" or not x["size"] or x["error"]:
            continue
        k = known.get((x["size"], x["sha256"]))
        if k:
            r = told(k, 0, x["size"])
            if k != p or k not in given:
                out[p] = r
            continue
        n = t.listing().get(p)
        r, pos = [], 0
        for o, ln in t.pieces(n) if n and not t.zf(n) and not t.sf(n) else []:
            b0 = max((b for b in blocks if b <= o), default=None)
            hit = blocks.get(b0)
            left = ln
            if hit and o + 1 <= b0 + hit[2]:
                m = min(left, b0 + hit[2] - o)
                part = told(hit[0], hit[1] + o - b0, m)
                if d.at(o, m) == base_bytes(base, o, m):
                    r += [{**q, "offset": q["offset"] + pos} for q in part]
                    pos, left, o = pos + m, left - m, o + m
            if left:
                b = d.at(o, left)
                r.append(zero(pos, left) if not any(b) else {"offset": pos, "length": left, "kind": "other", "what": "what the image has at these blocks", "sha256": hashlib.sha256(b).hexdigest()})
                pos += left
        out[p] = r or [{"offset": 0, "length": x["size"], "kind": "other", "what": "what the edits make of the file", "sha256": x["sha256"]}]
    for r in (r for rs in out.values() for r in rs or [] if r.get("at") == r["offset"]):
        del r["at"]                                            # as it is without the word
    out.update({p: None for p in given if p not in listed})    # the generator wrote it, and the disc shows it by another name or not at all
    for p in [p for p in out if p.endswith("~") and p.rstrip("~") in listed and t.listing()[p].name == Path(p).name.rstrip("~")]:
        q = p.rstrip("~")                                      # two objects of one shown name
        if listed[q]["type"] != "file":
            out[q] = out.pop(p)
    return dict(sorted(out.items()))


def unpacked(b):
    """The blocks of a file in the stored form of zisofs."""
    two = b[:8] == isoread.MAGIC2
    log, size = (b[11], struct.unpack("<Q", b[12:20])[0]) if two else (b[13], struct.unpack("<I", b[8:12])[0])
    n, wide = -(-size >> log), 8 if two else 4
    at = struct.unpack(f"<{n + 1}{'Q' if two else 'I'}", b[24 if two else 16:][:wide * (n + 1)])
    inflate = isoread.INFLATE[{1: b"PZ", 2: b"XZ", 4: b"ZD", 5: b"B2"}[b[10]] if two else b"pz"]
    for k in range(n):
        yield inflate(b[at[k]:at[k + 1]]) if at[k + 1] > at[k] else bytes(min(1 << log, size - (k << log)))


def base_bytes(base, o, n):
    with open(base, "rb") as f:
        f.seek(o)
        return f.read(n)


def holds(im, img, rules):
    import tally
    import tally_iso9660 as ti
    facts = ti.facts(str(img), im.start) if im.start is not None else ti.facts(str(img))
    v = facts["volume"]
    broken = set(v.get("iso9660:check.broken") or [])
    out = [f"breaks {x} too" for x in sorted(broken - im.also)] + [f"does not break {x}" for x in sorted(im.also - broken)]
    if broken ^ im.also:
        out.append("where: " + "; ".join(map(str, v.get("iso9660:check.where") or [])))
    got = tally.found_all(facts, {c: (rules[c], "") for c in im.cases if c in rules}, ti.VOLUME_PREFIXES)
    for c, x in im.cases.items():
        at = got.get(c)
        if not at or not x.root and at != "volume" and not set(at) & ti.own_paths(c, facts["objects"]):
            out.append(f"{c}: its rule does not hold on its own object: {rules.get(c)}: {str(at)[:200]}")
    return out


def attempt(slugs):
    WORK.mkdir(exist_ok=True)
    ims = {s: im for s, im in tables().items() if not slugs or any(fnmatch.fnmatch(s, w) for w in slugs)}
    rules, bad = case_rules(), 0
    (CATALOG / "designs").mkdir(exist_ok=True)
    for s, im in ims.items():
        d, img = im.design(), WORK / f"{s}.img"
        why = make(d, img)
        out = [why] if why else holds(im, img, rules)
        for x in out:
            print(f"{s}: {x}"[:700])
        bad += bool(out)
        if not out:
            c = {**contents(im, img), **(d.get("content") or {})}
            if c:
                d["content"] = c
            (CATALOG / "designs" / f"{s}.json").write_text(dl.dump(d), encoding="utf-8", errors="surrogateescape", newline="\n")
        shutil.rmtree(img.with_suffix(".src"), ignore_errors=True)
        (WORK / "other-volume.dd").unlink(missing_ok=True)
    print(f"{len(ims)} image(s) tried, {bad} with a problem")
    return 1 if bad else 0


# ---- the tables

def rows(path):
    return list(csv.DictReader(path.open(encoding="utf-8", newline=""), delimiter="\t", quoting=csv.QUOTE_NONE)) if path.is_file() else []


def case_rules():
    return {r["id"]: r["rule"] for r in rows(CATALOG / "case-rules.tsv")}


def write(path, head, lines):
    path.write_text("\n".join("\t".join(x) for x in [head, *lines]) + "\n", encoding="utf-8", errors="backslashreplace", newline="\n")


def write_tables():
    recs, old, out, gone = records.load(), {r["id"]: r for r in rows(CATALOG / "case-rules.tsv")}, [], []
    for c in sorted(recs):
        rule = c.replace("ISO9660-INV-", "")
        if "-INV-" in c:
            text = f"iso9660:check.broken~{rule}"
            out.append([c, f"{SUMS[rule]} & {text}" if rule in SUMS else text, ""])
            ks = breaks.kept(rule)
            for k, b in enumerate(records.routes(recs[c])):
                if k not in ks:
                    edit = "; ".join(f"{e['field']} = {e['value'][:40]}" for e in b["edits"][:3])
                    gone.append([f"{c} break {k + 1}", "same-mistake", re.sub(r"\s+", " ", edit)[:200], "the same check of a reader finds it as the kept break", f"{c} break {ks[0] + 1}"])
        elif c in old:
            out.append([c, old[c]["rule"], old[c].get("note") or ""])
        else:
            print(f"{c}: no rule")
    write(CATALOG / "case-rules.tsv", ["id", "rule", "note"], out)
    head = ["id", "class", "form", "reason", "kept instead"]
    kept = [list(r.values()) for r in rows(CATALOG / "pruned.tsv") if " break " not in (r.get("id") or "")]
    write(CATALOG / "pruned.tsv", head, kept + gone)
    tables()
    write(CATALOG / "rule-ok.tsv", ["check", "id", "reason"], sorted(map(list, set(dl.OK))))
    print(f"{len(out)} rules, {len(gone)} breaks without an image")


def registry():
    import phase2
    p = CATALOG / "rules.md"
    head = p.read_text(encoding="utf-8").split("## 8. ")[0].rstrip() + "\n\n"
    text = ["## 8. Scoped view keys", "", "Generated by `make-designs.py registry` from `REGISTRY` in `.claude/skills/corpus-iso9660/scripts/phase2.py`; do not edit by hand.", "",
            "| Key | Meaning | Kind | Encoding | Source |", "|---|---|---|---|---|"]
    text += [f"| `{k}` | " + " | ".join(x.replace("|", "/") for x in v) + " |" for k, v in phase2.REGISTRY.items()]
    p.write_text(head + "\n".join(text) + "\n", encoding="utf-8", newline="\n")
    print(f"{len(phase2.REGISTRY)} keys")


def plan():
    recs, ims, out = records.load(), tables(), []
    built = {p.name.removesuffix(".build.json") for p in (REPO / "images" / "iso9660").glob("*.build.json")}
    for s, im in ims.items():
        for c in im.cases:
            fmt = " ".join(x for x in im.design()["configuration"]["format"] if x not in ("$SRC", "$IMG", "-o", "-quiet", "-no_rc"))
            out.append([c, s, "broken" if im.also else "valid", fmt[:160], "built" if s in built else "designed"])
    for r in rows(CATALOG / "planned.tsv"):
        if r["image"] in ims:
            print(f"{r['image']}: designed, still in planned.tsv")
            continue
        out += [["ISO9660-" + c, r["image"], "valid", r["how"], "planned"] for c in r["cases"].split()]
    for c in {x[0] for x in out if x[4] == "planned"} & {x[0] for x in out if x[4] != "planned"}:
        print(f"{c}: planned and designed")
    out.sort()
    missing = sorted(set(recs) - {x[0] for x in out})
    print(f"without an image: {' '.join(missing) or 'none'}; unknown: {' '.join(sorted({x[0] for x in out} - set(recs))) or 'none'}")
    write(CATALOG / "fixture-plan.tsv", ["id", "image", "form", "how", "state"], out)
    images = collections.defaultdict(list)
    for x in out:
        images[x[1]].append(x)
    md = ["# ISO 9660 fixture plan", "", "Generated by `make-designs.py plan`; do not edit by hand. One image for each broken form, the valid forms packed by what one writer's command gives.", ""]
    for form in ("valid", "broken"):
        some = {k: v for k, v in sorted(images.items()) if v[0][2] == form}
        md += [f"## {form.capitalize()}: {len(some)} images", "", "| Image | Cases | How | State |", "|---|---|---|---|"]
        md += [f"| {k} | {', '.join(x[0].replace('ISO9660-', '') for x in v)} | {v[0][3].replace('|', '/')} | {v[0][4]} |" for k, v in some.items()] + [""]
    (CATALOG / "fixture-plan.md").write_text("\n".join(md), encoding="utf-8", errors="backslashreplace", newline="\n")
    print(collections.Counter(v[0][2] + " " + v[0][4] for v in images.values()))


def readmes():
    recs, n = records.load(), 0
    for s, im in tables().items():
        p = REPO / "images" / "iso9660" / f"{s}.readme.md"
        text = p.read_text(encoding="utf-8") if p.is_file() else ""
        if "<fill" not in text:
            continue
        c = next(iter(im.cases))
        said = f"This does not hold here: {recs[c]['rule'].rstrip('.')}." if im.also else im.purpose[:1].upper() + im.purpose[1:].rstrip(".") + "."
        if len(im.cases) == 1:
            said += f" What a careless reader does with it: {im.cases[c].shows.rstrip('.')}." if im.cases[c].shows else ""
        else:
            said += " Each form lies in a folder with the case's ID without its prefix and dash, or is a state of the volume; the build record's design says what a wrong reader shows of it."
        p.write_text(re.sub(r"<fill:[^>]*>", lambda m: said, text), encoding="utf-8", newline="\n")
        n += 1
    print(f"{n} readme(s) filled")


def main():
    a = sys.argv[1:] or ["-h"]
    if a[0] == "try":
        return attempt(a[1:])
    if a[0] in ("tables", "registry", "plan", "readmes"):
        return {"tables": write_tables, "registry": registry, "plan": plan, "readmes": readmes}[a[0]]()
    if a[0] == "list":
        for s, im in tables().items():
            print(s, *im.cases)
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())
