#!/usr/bin/env python3
"""exFAT's designs, from the catalog's records (records.py: every broken form, and valid ones that are an edit of a plain volume) and the tables cases_*.py.

    make-designs.py try [SLUG|PREFIX* ...]   build each image in one VM boot per few images, apply its edits, and hold it: a broken one breaks its rule
                                             and the record's also_breaks and nothing else; a valid one breaks nothing, and each of its case rules holds.
                                             Prints a line for each problem, and writes the design of each image without one
    make-designs.py tables                   case-rules.tsv: the lines of the invariants; rule-ok.tsv
    make-designs.py registry                 rules.md section 8 from phase2.py's REGISTRY
    make-designs.py plan                     fixture-plan.tsv and .md: every case and break, its image, designed and built or not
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
# the invariants whose broken form may leave a checksum wrong, and the structures whose checksum it is: their rule names the fact
SUMS = {c: ("exfat:region",) if "-REGION-" in c or "-BOOT-" in c else ("exfat:set",) if "-SET-" in c else ("exfat:upcase",) if "-UPCASE-" in c else ("exfat:guid",) for c in tally_exfat.CHECKSUM_CASES}
AT_ONCE = 4                                                    # the disks that vm-run.sh has nodes for


def shows(rec):
    wrong, right = records.mistake(rec)
    return re.sub(r"\s+", " ", f"{wrong[:1].upper()}{wrong[1:].rstrip(';')}" + (f" Right: {right}" if right else ""))[:900]


def break_shows():
    """break-shows.tsv: of a rule with two images, what each one shows. The other rules say it in their notes."""
    return {r["break"]: f"{r['wrong']} Right: {r['right']}" for r in rows(CATALOG / "break-shows.tsv")}


def from_record(slug, base, *parts, purpose="", **extra):
    """An image of a plain base with the edits of routes: parts are (case, number of its route)."""
    recs, own = records.load(), break_shows()
    fmt, size, fill = records.BASES[base]
    told = records.CONTENT.get(slug.replace("exfat-", "", 1))
    im = dl.Image(slug, fmt, size, plain=True, purpose=purpose, **({"content": told} if told else {}), **extra)
    fill(im)
    for cid, k in parts:
        r = recs["EXFAT-" + cid]
        with im.case(cid, shows=own.get(f"{cid}-b{k}") or shows(r), root=True):
            im.ed(*records.edits(cid, k, records.routes(r)[k]))
    return im


def breaks():
    for cid, r in records.load().items():
        if "-INV-" not in cid:
            continue
        for k, route in enumerate(records.routes(r)):
            short = cid.replace("EXFAT-", "")
            base = "INV-NAME-006" if short == "INV-NAME-006" else route["base"].replace("EXFAT-", "")
            base = records.OTHERS.get((short, k), {}).get("base", base)
            im = from_record(f"exfat-{short.lower()}-b{k}", base, (short, k), purpose=f"{r['rule' if 'rule' in r else 'title']}: broken")
            im.also = {short[4:]} | {a.replace("EXFAT-INV-", "") for a in route.get("also_breaks") or []}


def tables():
    breaks()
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
    want = getattr(im, "also", set())
    out = [f"breaks {x} too" for x in sorted(broken - want)] + [f"does not break {x}" for x in sorted(want - broken)]
    if broken ^ want:
        out.append("where: " + "; ".join(facts["volume"].get("exfat:check.where") or []))
    got = tally.found_all(facts, {c: (rules[c], "") for c in im.cases if c in rules}, tally_exfat.VOLUME_PREFIXES)
    for c, x in im.cases.items():
        for form in x.forms:
            at = tally.found_all(facts, {c: (form, "")}, tally_exfat.VOLUME_PREFIXES).get(c)
            if not at or not x.root and at != "volume" and not set(at) & tally_exfat.own_paths(c, facts["objects"]):
                out.append(f"{c}: no object of its own has the form {form}")
        at = got.get(c)
        if not at or not im.cases[c].root and at != "volume" and not set(at) & tally_exfat.own_paths(c, facts["objects"]):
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
    return {r["id"]: r["rule"] for r in rows(CATALOG / "case-rules.tsv")}


def write(path, head, lines):
    path.write_text("\n".join("\t".join(x) for x in [head, *lines]) + "\n", encoding="utf-8", errors="backslashreplace", newline="\n")


def write_tables():
    recs, old = records.load(), {r["id"]: r for r in rows(CATALOG / "case-rules.tsv")}
    out = []
    for c in sorted(recs):
        if "-INV-" in c:
            rule = f"exfat:check.broken~{c.replace('EXFAT-INV-', '')}"
            alts = [f"{rule} & {w}" for w in tally_exfat.WRONG_CHECKSUMS if w.split(".")[0] in SUMS.get(c, ())] if c in SUMS else []
            out.append([c, " | ".join([*alts, rule]), "partial: the first forms name the wrong checksum that they explain" if alts else ""])
            if alts:                                           # rule-check.py: the last form alone is the rule
                dl.OK.append(("always", c, "the last form is the rule, the others name the wrong checksum for tally.py checksums"))
        elif c in old:
            out.append([c, dl.expand(old[c]["rule"]), old[c].get("note") or ""])
        else:
            print(f"{c}: no rule")
    write(CATALOG / "case-rules.tsv", ["id", "rule", "note"], out)
    tables()
    dl.OK += [("unbuilt", "EXFAT-STATE-003", "ClearToZero alone shows the mistake that the reserved bits show (pruned.tsv)"),
              ("unbuilt", "EXFAT-INV-REGION-004", "the break wants a sound main region; the form is there for a volume that breaks more")]
    write(CATALOG / "rule-ok.tsv", ["check", "id", "reason"], sorted(map(list, set(dl.OK))))


def registry():
    import phase2
    p = CATALOG / "rules.md"
    head = p.read_text(encoding="utf-8").split("## 8. Scoped view keys")[0]
    body = ["## 8. Scoped view keys", "", "Written by `make-designs.py registry` from `REGISTRY` in the plug-in's phase2.py; do not edit by hand. The disk's own values are the tally's",
            "facts (`facts.md`).", "", "| Key | Meaning | Kind | Encoding | Source |", "|---|---|---|---|---|"]
    body += [f"| `{k}` | {m} | {kind} | {enc} | {src} |" for k, (m, kind, enc, src) in phase2.REGISTRY.items()]
    p.write_text(head + "\n".join(body) + "\n", encoding="utf-8", newline="\n")


def plan():
    """What is designed comes from the tables, what is not from planned.tsv (image, cases, how): an image leaves that file when its design is there."""
    ims, recs, out = tables(), records.load(), []
    built = {p.name.split(".")[0] for p in (REPO / "images" / "exfat").glob("*.manifest.json")}
    for s, im in ims.items():
        for c in im.cases:
            out.append([c, s, "broken" if "-INV-" in c else "valid", " ".join(im.format[:-1]) + f" on {im.size}", "built" if s in built else "designed"])
    for r in rows(CATALOG / "planned.tsv"):
        if r["image"] in ims:
            print(f"{r['image']}: designed, still in planned.tsv")
        for c in r["cases"].split():
            out.append(["EXFAT-" + c, r["image"], "valid", r["how"], "planned"])
    out.sort()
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
        if getattr(im, "also", None):
            c = next(iter(im.cases))
            said = f"This does not hold here: {recs[c]['rule'].rstrip('.')}."
        if len(im.cases) == 1:
            own = {r["break"]: r["wrong"] for r in rows(CATALOG / "break-shows.tsv")}.get(next(iter(im.cases)).replace("EXFAT-", "", 1) + s[s.rfind("-b"):])
            wrong = (own[:1].lower() + own[1:] if own else records.mistake(recs[next(iter(im.cases))])[0]).strip().rstrip(".;")
            said += f" What a careless reader does with it: {wrong}." if wrong else ""
        else:
            said += " Each form lies in a folder with the case's ID, or is a state of the volume; the build record's design says what a wrong reader shows of it."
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
