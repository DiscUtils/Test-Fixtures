#!/usr/bin/env python3
"""exFAT's designs, from the catalog's records (records.py: every case that is an edit of a plain volume) and the tables cases_*.py.

    make-designs.py try [SLUG|PREFIX* ...]   build each image in one VM boot per few images, apply its edits, and hold it: what exfatread.py finds broken
                                             are the image's cases for broken forms and nothing else, and each case's tally rule holds. Prints a line
                                             for each problem, and writes the design of each image without one
    make-designs.py --check                  compare the tables with the catalog's designs, fixture plan and cases, and write nothing
    make-designs.py registry                 rules.md section 8 from phase2.py's REGISTRY
    make-designs.py plan                     fixture-plan.tsv and .md: every case, its image, designed and built or not
    make-designs.py readmes                  the purpose of each built image's readme that has none yet: what the image is, and what a careless reader does with it
    make-designs.py list                     slug, cases
In WSL as root (try). Images stay in /root/exfat-trial. Python 3.10+, standard library only."""
import collections
import csv
import fnmatch
import hashlib
import importlib
import json
import os
import re
import shlex
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
COMMON = REPO / "tools" / "corpus" / "common"
sys.path[:0] = [str(HERE), str(REPO / "tools" / "corpus" / "phase2"), str(COMMON)]
import designlib as dl  # noqa: E402
import records  # noqa: E402
import tally_exfat  # noqa: E402

CATALOG = records.CATALOG
WORK = Path(os.environ.get("CORPUS_WORK_ROOT", "/root")) / "exfat-trial"
VM, KERNEL = "/opt/corpus/vm/vm-run.sh", "7.3-btrfs"
PATHS = "/opt/corpus/tools/exfatprogs-1.4.5/sbin:/opt/corpus/tools/exfatprogs-1.4.5/bin:/opt/corpus/tools/exfat-1.4.0/sbin"
AT_ONCE = 4                                                    # the disks that vm-run.sh has nodes for


def shows(rec):
    return re.sub(r"\s+", " ", rec["mistake"])[:900]


def break_shows():
    """break-shows.tsv: of a case whose record says it shortly, what a reader does and what is right."""
    out = {}
    for r in rows(CATALOG / "break-shows.tsv"):
        out.setdefault(r["break"], f"{r['wrong']} Right: {r['right']}")
    return out


def from_record(slug, base, *cases, purpose="", **extra):
    """An image of a plain base with the edits of the cases' records."""
    recs, own = records.load(), break_shows()
    fmt, size, fill = records.BASES[base]
    if told := records.CONTENT.get(slug):
        extra["content"] = told
    im = dl.Image(slug, fmt, size, plain=True, purpose=purpose, **extra)
    fill(im)
    for cid in cases:
        with im.case(cid, shows=own.get(cid) or shows(recs[cid]), root=True):
            im.ed(*records.edits(cid, records.routes(recs[cid])[0]))
    return im


def edit_images():
    """An image for each case that is one edit of a plain base: the broken ones, and the forms the specification forbids that a reader reads."""
    names = rows(CATALOG / "names.tsv")                      # an image built from a broken form keeps the edit of one route
    images = {r["new"]: r["new_image"] for r in reversed(names) if "-INV-" in r["old"] and r["new_image"] and not r["reason"].startswith("merged")}
    for cid, r in records.load().items():
        if r["class"] == "VAL" and cid not in images:
            continue
        route = records.routes(r)[0]
        if str(route["edits"][0]["value"]).startswith("truncate:"):      # a cut of the image, no edit of the field editor: cases_edited.py makes it
            continue
        base = cid if cid == "EXFAT-GRD-NAME-014" else route["base"]
        base = records.OTHERS.get(cid, {}).get("base", base)
        from_record(images.get(cid, cid.lower()), base, cid, purpose=f"{r['scenario']}: broken" if r["class"] != "VAL" else r["scenario"])
    # the second image of the date case: another of the three timestamps
    im = dl.Image("exfat-val-shared-2", *records.BASES["EXFAT-VAL-BOOT-006"][:2], plain=True, purpose="a timestamp with no real date")
    records.BASES["EXFAT-VAL-BOOT-006"][2](im)
    with im.case("EXFAT-VAL-TIME-009", shows=shows(records.load()["EXFAT-VAL-TIME-009"]), root=True):
        im.ed("File entry of path /a.bin", "LastAccessedTimestamp@16", "u32le 0x00000000", "--sums", "set of path /a.bin")


def tables():
    edit_images()
    for p in sorted(HERE.glob("cases_*.py")):
        importlib.import_module(p.stem).images(sys.modules[__name__])
    return dl.IMAGES


# ---- the trial

def argv(step, dev, mnt):
    out = [a.replace("$MOUNT", mnt).replace("$DEV", dev).replace("$SEED", dl.SEED) for a in step["argv"]]
    head = {"$CONTENT": ["python3", str(COMMON / "content.py")], "$OPS": ["python3", str(HERE / "ops.py")]}.get(out[0], [out[0]])
    return head + out[1:] + (["--stream", "2"] if "--seed" in out else [])


def split(d):
    n = next((i for i, s in enumerate(d["steps"]) if s.get("where") == "host"), len(d["steps"]))
    return d["steps"][:n], d["steps"][n:]


def base_path(d):
    """Where the trial keeps the volume of a design before its edits."""
    first, _ = split(d)
    key = hashlib.sha256(json.dumps([d["configuration"], [s["argv"] for s in first]], sort_keys=True).encode()).hexdigest()[:16]
    return WORK / f"base-{key}.img"


def bases(designs):
    """The images after all steps on the mounted volume; designs that share them share one image."""
    todo = {}
    for d in designs:
        first, rest = split(d)
        if any(s.get("where") != "host" for s in rest):        # steps on the mounted volume behind an edit: only a build can try it
            continue
        d["_base"] = base_path(d)
        key = d["_base"].stem[5:]
        if not d["_base"].is_file():
            todo[key] = (d, first)
    env = {**os.environ, "PATH": PATHS + ":" + os.environ["PATH"], "TZ": "UTC", "LC_ALL": "C.UTF-8"}
    items = list(todo.items())
    for n in range(0, len(items), AT_ONCE):
        part, lines, disks = items[n:n + AT_ONCE], ["set -e", "mkdir -p /run/m"], []
        for i, (key, (d, first)) in enumerate(part):
            img, dev, cfg = WORK / f"making-{key}.img", f"/dev/vd{chr(97 + i)}", d["configuration"]
            img.unlink(missing_ok=True)
            subprocess.run(["truncate", "-s", cfg["size"], str(img)], check=True)
            r = subprocess.run([a.replace("$IMG", str(img)).replace("$UPCASE", str(HERE / "upcase")) for a in cfg["format"]], env=env, capture_output=True, text=True)
            if r.returncode:
                raise SystemExit(f"{d['slug']}: {r.stdout}{r.stderr}")
            mount = ["mount", "-t", "exfat", "-o", ",".join(cfg["mount"]), dev, "/run/m"]
            lines += [f"echo '{d['slug']}'"] + [shlex.join(x) for x in [mount, ["mkdir", "/run/m/cases"], *[argv(s, dev, "/run/m") for s in first], ["umount", "/run/m"]]]
            disks += ["--disk", str(img)]
        script = WORK / "making.sh"
        script.write_text("\n".join(lines) + "\n", encoding="utf-8")
        r = subprocess.run([VM, "--kernel", KERNEL, "--mem", os.environ.get("CORPUS_VM_MEM", "2G"), *disks, "--", "env", f"PATH={env['PATH']}", "LC_ALL=C.UTF-8", "TZ=UTC", "bash", str(script)], capture_output=True, text=True, errors="replace")
        if r.returncode:
            raise SystemExit(f"trial boot: exit {r.returncode}: {(r.stdout + r.stderr)[-1500:]}")
        for key, _ in part:
            (WORK / f"making-{key}.img").rename(WORK / f"base-{key}.img")


def make(d, img):
    """The image of a design: the base, then the edits."""
    subprocess.run(["cp", "--sparse=always", str(d["_base"]), str(img)], check=True)
    for s in split(d)[1]:
        a = [x.replace("$IMG", str(img)) for x in s["argv"]]
        a = ["python3", str(HERE / "exfatedit.py"), *a[1:]] if a[0] == "$EXFATEDIT" else a
        r = subprocess.run(a, capture_output=True, text=True, env={**os.environ, "PATH": PATHS + ":" + os.environ["PATH"]})
        if r.returncode:
            return f"{a[0]}: {(r.stderr or r.stdout).strip()[-300:]}"
    return None


def holds(im, img, rules):
    import tally
    import tally_exfat
    facts = tally_exfat.facts(img)
    broken = set(facts["volume"].get("exfat:check.broken") or [])
    recs = records.load()
    want = {c for c in im.cases if recs[c]["class"] != "VAL"}
    out = [f"breaks {x} too" for x in sorted(broken - want) if recs.get(x, {}).get("class") != "VAL"] + [f"does not break {x}" for x in sorted(want - broken)]
    if out:
        out.append("where: " + "; ".join(facts["volume"].get("exfat:check.where") or []))
    got = tally.found_all(facts, {c: (rules[c], "") for c in im.cases if c in rules}, tally_exfat.VOLUME_PREFIXES)
    for c, x in im.cases.items():
        for form in x.forms:
            at = tally.found_all(facts, {c: (form, "")}, tally_exfat.VOLUME_PREFIXES).get(c)
            if not at or not x.root and at != "volume" and not set(at) & tally_exfat.own_paths(dl.folder(c), facts["objects"]):
                out.append(f"{c}: no object of its own has the form {form}")
        at = got.get(c)
        if not at or not im.cases[c].root and at != "volume" and not set(at) & tally_exfat.own_paths(dl.folder(c), facts["objects"]):
            out.append(f"{c}: its rule does not hold on its own object: {rules.get(c)}: {at}")
    return out


def attempt(slugs):
    WORK.mkdir(exist_ok=True)
    ims = {s: im for s, im in tables().items() if not slugs or any(fnmatch.fnmatch(s, w) for w in slugs)}
    designs, rules, bad = {s: im.design() for s, im in ims.items()}, case_rules(), 0
    bases([d for d in designs.values()])
    (CATALOG / "designs").mkdir(exist_ok=True)
    for s, im in ims.items():
        d, img = designs[s], WORK / f"{s}.img"
        if "_base" not in d:
            print(f"{s}: written untried, the build shows it")
            (CATALOG / "designs" / f"{s}.json").write_text(dl.dump(d), encoding="utf-8", newline="\n")
            continue
        why = make(d, img)
        out = [why] if why else holds(im, img, rules)
        d.pop("_base")
        for x in out:
            print(f"{s}: {x}"[:600])
        bad += bool(out)
        if not out:
            (CATALOG / "designs" / f"{s}.json").write_text(dl.dump(d), encoding="utf-8", newline="\n")
    print(f"{len(ims)} image(s) tried, {bad} with a problem")
    return 1 if bad else 0


# ---- the tables

def rows(path):
    return list(csv.DictReader(path.open(encoding="utf-8", newline=""), delimiter="\t", quoting=csv.QUOTE_NONE)) if path.is_file() else []


def case_rules():
    return {r["id"]: r["rule"] for r in rows(CATALOG / "tally-rules.tsv")}


def write(path, head, lines):
    path.write_text("\n".join("\t".join(x) for x in [head, *lines]) + "\n", encoding="utf-8", errors="backslashreplace", newline="\n")


def registry():
    import phase2
    p = CATALOG / "rules.md"
    head = p.read_text(encoding="utf-8").split("## 8. Scoped view keys")[0]
    body = ["## 8. Scoped view keys", "", "Written by `make-designs.py registry` from `REGISTRY` in the plug-in's phase2.py; do not edit by hand. The disk's own values are the tally's",
            "facts (`facts.md`).", "", "| Key | Meaning | Kind | Encoding | Source |", "|---|---|---|---|---|"]
    body += [f"| `{k}` | {m} | {kind} | {enc} | {src} |" for k, (m, kind, enc, src) in phase2.REGISTRY.items()]
    p.write_text(head + "\n".join(body) + "\n", encoding="utf-8", newline="\n")


def plan_rows(ims):
    recs, out = records.load(), []
    built = {p.name.split(".")[0] for p in (REPO / "images" / "exfat").glob("*.manifest.json")}
    for s, im in ims.items():
        for c in im.cases:
            out.append([c, s, "valid" if recs[c]["class"] == "VAL" else "broken", " ".join(im.format[:-1]) + f" on {im.size}", "built" if s in built else "designed"])
    return sorted(out)


def check():
    """What of the catalog is not what the tables here say, a line each; nothing is written. Of a design only what decides its image and names its cases
    is compared (stale.py DECIDES). A closed build's design is written by hand and no table has it (the disks that another system wrote)."""
    import stale
    ims, recs, out = tables(), records.load(), []
    tags = lambda d: {c for s in d["steps"] for c in s.get("case") or []}  # noqa: E731
    closed = {}
    for p in sorted((CATALOG / "designs").glob("*.json")):
        d = json.loads(p.read_text(encoding="utf-8"))
        if d.get("closed"):
            closed[p.stem] = set(d.get("shows") or {})
        elif p.stem not in ims:
            out.append(f"designs: {p.stem}: no image in the tables")
    for slug, im in ims.items():
        d, p = json.loads(dl.dump(im.design())), CATALOG / "designs" / f"{slug}.json"
        if not p.is_file():
            out.append(f"designs: {slug}: no design in the catalog")
            continue
        have = json.loads(p.read_text(encoding="utf-8"))
        differ = [k for k in stale.DECIDES if stale.design_hash({k: have[k]} if k in have else {}) != stale.design_hash({k: d[k]} if k in d else {})]
        if differ:
            out.append(f"designs: {slug}: {', '.join(differ)} differ(s)")
        if tags(have) != tags(d):
            out.append(f"designs: {slug}: the steps name {' '.join(sorted(tags(have))) or 'no case'}, the tables {' '.join(sorted(tags(d))) or 'none'}")
        if set(have.get("shows") or {}) != set(im.cases):
            out.append(f"designs: {slug}: shows is of {' '.join(sorted(have.get('shows') or {})) or 'no case'}, the tables' cases are {' '.join(sorted(im.cases))}")
    planned = {(r["id"], r["image"]) for r in rows(CATALOG / "fixture-plan.tsv") if r["image"] not in closed}
    ours = {(x[0], x[1]) for x in plan_rows(ims)}
    out += [f"fixture-plan.tsv: {c} {s}: not in the catalog" for c, s in sorted(ours - planned)]
    out += [f"fixture-plan.tsv: {c} {s}: not in the tables" for c, s in sorted(planned - ours)]
    named = {c for im in ims.values() for c in im.cases}
    out += [f"cases: {c}: no image in the tables" for c in sorted(set(recs) - named)]
    out += [f"cases: {c}: in the tables, not in the catalog" for c in sorted((named.union(*closed.values())) - set(recs))]
    print("\n".join(out + [f"{len(out)} difference(s)"]))
    return 1 if out else 0


def plan():
    """fixture-plan.tsv and .md from the tables: which image serves which case."""
    ims, recs = tables(), records.load()
    out = plan_rows(ims)
    missing = sorted(set(recs) - {x[0] for x in out})
    print(f"without an image: {' '.join(missing) or 'none'}; unknown: {' '.join(sorted({x[0] for x in out} - set(recs))) or 'none'}")
    write(CATALOG / "fixture-plan.tsv", ["id", "image", "form", "how", "state"], out)
    images = collections.defaultdict(list)
    for x in out:
        images[x[1]].append(x)
    md = ["# exFAT fixture plan", "", "Generated by `make-designs.py plan`; do not edit by hand. One image for each broken form, the valid forms packed by what one volume can hold.", ""]
    for form in ("valid", "broken"):
        some = {k: v for k, v in sorted(images.items()) if v[0][2] == form}
        md += [f"## {form.capitalize()}: {len(some)} images", "", "| Image | Cases | How | State |", "|---|---|---|---|"]
        md += [f"| {k} | {', '.join(x[0].replace('EXFAT-', '') for x in v)} | {v[0][3].replace('|', '/')} | {v[0][4]} |" for k, v in some.items()] + [""]
    (CATALOG / "fixture-plan.md").write_text("\n".join(md), encoding="utf-8", errors="backslashreplace", newline="\n")
    print(collections.Counter(v[0][2] + " " + v[0][4] for v in images.values()))


def readmes():
    recs, n = records.load(), 0
    for s, im in tables().items():
        p = REPO / "images" / "exfat" / f"{s}.readme.md"
        text = p.read_text(encoding="utf-8") if p.is_file() else ""
        if "<fill" not in text:
            continue
        said = im.purpose[:1].upper() + im.purpose[1:].rstrip(".") + "."
        if len(im.cases) == 1:
            said += " What a careless reader does with it: " + recs[next(iter(im.cases))]["mistake"].strip().rstrip(".;") + "."
        else:
            said += " Each form lies in a folder with the case's ID, or is a state of the volume; the build record's design says what a wrong reader shows of it."
        p.write_text(re.sub(r"<fill:[^>]*>", lambda m: said, text), encoding="utf-8", newline="\n")
        n += 1
    print(f"{n} readme(s) filled")


def main():
    a = sys.argv[1:] or ["-h"]
    if a[0] == "--check":
        return check()
    if a[0] == "try":
        return attempt(a[1:])
    if a[0] in ("registry", "plan", "readmes"):
        return {"registry": registry, "plan": plan, "readmes": readmes}[a[0]]()
    if a[0] == "list":
        for s, im in tables().items():
            print(s, *im.cases)
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())
