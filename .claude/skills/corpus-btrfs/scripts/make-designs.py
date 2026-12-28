#!/usr/bin/env python3
"""The designs of the Btrfs images: the valid ones of planned.py, whose steps the tables cases_*.py write, and one for each broken form of invariants.jsonl, whose edits breaks*.py write.

    make-designs.py try [SLUG|PREFIX* ...]   build each image in a VM boot, apply its edits, and hold it: a broken one breaks its rule and the record's
                                             also_breaks and nothing else; a valid one breaks nothing, and each of its case rules holds on the case's own object.
                                             Prints a line for each problem, and writes the design of each image without one
    make-designs.py tables                   case-rules.tsv and rule-ok.tsv
    make-designs.py registry                 rules.md section 8 from phase2.py's REGISTRY
    make-designs.py plan                     fixture-plan.tsv and .md: every case and break, its image, planned, designed or built
    make-designs.py readmes                  the purpose of each built image's readme that has none yet
    make-designs.py list                     slug, cases
In WSL as root (try). Images stay in /root/btrfs-trial. Python 3.10+."""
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
import planned  # noqa: E402

CATALOG = dl.CATALOG
WORK = Path(os.environ.get("CORPUS_WORK_ROOT", "/root")) / "btrfs-trial"
VM, KERNEL = str(HERE.parents[1] / "corpus-base-setup" / "scripts" / "vm" / "vm-run.sh"), "7.3-btrfs"
PATHS = "/opt/corpus/tools/btrfs-progs-7.3/bin"


def load(name):
    return {r["id"]: r for r in map(json.loads, (CATALOG / name).read_text(encoding="utf-8").splitlines())}


def broken_slug(cid, k):
    return f"{cid.lower()}-b{k}"


def breaks_of():
    """BASES and BREAKS of breaks.py and of the two files of its kind beside it, where they are there; an entry stands in one of them."""
    bases, out = {}, {}
    for name in ("breaks", "breaks_volume", "breaks_tree"):
        if not (HERE / f"{name}.py").is_file():
            continue
        m = importlib.import_module(name)
        for mine, all_ in ((m.BASES, bases), (m.BREAKS, out)):
            if two := [k for k in mine if k in all_ and mine[k] is not all_[k]]:
                raise SystemExit(f"{name}.py: written twice: {two}")
            all_.update(mine)
    return bases, out


def tables(slugs=()):
    """All images, or, when every one of `slugs` is a broken one or none is, only those of that kind: the files of the other kind may be half written."""
    broken = {s.startswith("btrfs-inv-") for s in slugs}
    for p in sorted(HERE.glob("cases_*.py")) if broken != {True} else ():
        importlib.import_module(p.stem)
    for s, im in dl.IMAGES.items():                            # a case may lie on several images; its own is the planned one
        im.also = set(im.breaks)
    if broken == {False}:
        return dl.IMAGES
    recs = load("invariants.jsonl")
    bases, breaks = breaks_of()
    for (short, k), (base, edits, shows, *more) in breaks.items():
        cid = "BTRFS-INV-" + short
        b = recs[cid]["break"]
        b = b[k] if isinstance(b, list) else b
        im = bases[base](broken_slug(cid, k), purpose=f"{recs[cid]['rule']}: broken")
        with im.case(cid, shows, root=True):
            im.ed(*[w for e in edits for w in e if w is not None])
        im.extra.update(*more)
        if any(e.get("action") == "refuses" for e in recs[cid]["expected"]["reader"]):
            im.extra["refuses"] = True
        else:                                                  # the driver names the damage at every read of it, with counters that differ by the boot
            im.extra["kernel_warnings_expected"] = True
        im.also = {short} | {a.replace("BTRFS-INV-", "") for a in b.get("also_breaks") or []}
    return dl.IMAGES


# ---- the trial

def argv(step, mnt):
    out = [re.sub(r"\$DEV(\d*)", lambda m: "/dev/vd" + chr(97 + int(m[1] or 0)), a.replace("$MOUNT", mnt).replace("$SEED", dl.SEED)) for a in step["argv"]]
    head = {"$CONTENT": ["python3", str(COMMON / "content.py")], "$OPS": ["python3", str(HERE / "ops.py")], "$FSOP": ["python3", str(COMMON / "fsop.py")]}.get(out[0], [out[0]])
    return head + out[1:] + (["--stream", "2"] if "--seed" in out and "--stream" not in out else [])


def split(d):
    n = next((i for i, s in enumerate(d["steps"]) if s.get("where") == "host"), len(d["steps"]))
    return d["steps"][:n], d["steps"][n:]


def disks(stem, d):
    return [WORK / f"{stem}{n or ''}.img" for n in range(1 + len(d["configuration"].get("devices") or []))]


def base_of(d):
    """Where the trial keeps the volume of a design before its edits, made when it is not there: one boot each, so a crash ends only its own."""
    first, rest = split(d)
    # steps on the mounted volume behind an edit, another writer, another kernel: only a build can try it
    if any(s.get("where") != "host" for s in rest) or "writers" in d or any("kernel" in s for s in first) or d["configuration"]["format"][0] != "mkfs.btrfs":
        return None
    cfg = d["configuration"]
    key = hashlib.sha256(json.dumps([cfg, [s.get("argv") or s["crash"] for s in first], *([d["source"]] if "source" in d else [])], sort_keys=True).encode()).hexdigest()[:16]
    done = disks(f"base-{key}-", d)
    if all(p.is_file() for p in done):
        return done
    made = disks(f"making-{key}-", d)
    for p, size in zip(made, [cfg["size"], *[x["size"] for x in cfg.get("devices") or []]]):
        p.unlink(missing_ok=True)
        subprocess.run(["truncate", "-s", size, str(p)], check=True)
    src = WORK / f"making-{key}.src"
    env = {**os.environ, "PATH": PATHS + ":" + os.environ["PATH"], "TZ": "UTC", "LC_ALL": "C.UTF-8"}
    if "source" in d:
        subprocess.run(["rm", "-rf", str(src)], check=True)
        src.mkdir()
        for s in d["source"]:
            subprocess.run(argv({"argv": [a.replace("$SRC", str(src)) for a in s["argv"]]}, ""), env=env, check=True)
    r = subprocess.run([re.sub(r"^\$IMG(\d*)$", lambda m: str(made[int(m[1] or 0)]), a.replace("$SRC", str(src))) for a in cfg["format"]], env=env, capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(f"{d['slug']}: {r.stdout}{r.stderr}")
    if "source" in d and not first:
        for a, b in zip(made, done):
            a.rename(b)
        return done
    crash = first and "crash" in first[-1]
    lines = ["set -e", "mount -t devtmpfs dev /dev 2>/dev/null || true", "mkdir -p /run/m"] + (["btrfs device scan >/dev/null"] if len(made) > 1 else [])
    lines += [shlex.join(x) for x in [["mount", "-t", "btrfs", "-o", ",".join(cfg["mount"]), "/dev/vda", "/run/m"], ["mkdir", "/run/m/cases"], *[argv(s, "/run/m") for s in first if "argv" in s]]]
    lines += ["echo steps-done", "echo o > /proc/sysrq-trigger", "sleep 60"] if crash else ["umount /run/m", "echo steps-done"]
    script = WORK / f"making-{key}.sh"
    script.write_text("\n".join(lines) + "\n", encoding="utf-8")
    r = subprocess.run([VM, "--kernel", KERNEL, "--mem", os.environ.get("CORPUS_VM_MEM", "2G"), *[w for p in made for w in ("--disk", str(p))], "--", "env", f"PATH={env['PATH']}",
                        "LC_ALL=C.UTF-8", "TZ=UTC", "bash", str(script)], capture_output=True, text=True, errors="replace")
    if "steps-done" not in r.stdout or r.returncode and not crash:
        raise SystemExit(f"{d['slug']}: trial boot: exit {r.returncode}: {(r.stdout + r.stderr)[-1500:]}")
    for a, b in zip(made, done):
        a.rename(b)
    return done


def make(d, base):
    """The images of a design: the base, then the edits. (paths, what went wrong or None)"""
    out = disks(f"{d['slug']}-", d)
    for a, b in zip(base, out):
        subprocess.run(["cp", "--sparse=always", str(a), str(b)], check=True)
    for s in split(d)[1]:
        a = [re.sub(r"^\$IMG(\d*)$", lambda m: str(out[int(m[1] or 0)]), x) for x in s["argv"]]
        a = ["python3", str(HERE / "btrfsedit.py"), *map(str, out), *a[2:]] if a[0] == "$BTRFSEDIT" else a
        r = subprocess.run(a, capture_output=True, text=True, env={**os.environ, "PATH": PATHS + ":" + os.environ["PATH"]})
        if r.returncode:
            return out, f"{a[0]}: {(r.stderr or r.stdout).strip()[-300:]}"
    gone = sum(bool(x.get("missing")) for x in d["configuration"].get("devices") or [])
    return out[:len(out) - gone], None


def holds(im, imgs, rules):
    import tally
    import tally_btrfs
    facts = tally_btrfs.facts(imgs[0], imgs[1:])
    broken = set(facts["volume"].get("btrfs:check.broken") or [])
    out = [f"breaks {x} too" for x in sorted(broken - im.also)] + [f"does not break {x}" for x in sorted(im.also - broken)]
    if broken ^ im.also:
        out.append("where: " + "; ".join(facts["volume"].get("btrfs:check.where") or []))
    own = lambda c, rule: tally.found_all(facts, {c: (rule, "")}, tally_btrfs.VOLUME_PREFIXES).get(c)  # noqa: E731
    for c, x in im.cases.items():
        for rule in [rules[c], *x.forms]:
            at = own(c, rule)
            if not at or not x.root and at != "volume" and not set(at) & tally_btrfs.own_paths(c, facts["objects"]):
                out.append(f"{c}: does not hold on its own object: {rule}: {at}")
    return out


def hidden(base, imgs):
    """The files of the volume before the edits that a right reader does not come to after them: the design says that they are not in the view."""
    from btrfsread import Refused, Vol, entries

    def paths(ps, *kinds, **how):
        return {x["path"].decode("utf-8", "backslashreplace") for x in entries(Vol([str(p) for p in ps], **how).open()) if not kinds or x["type"] in kinds}
    try:
        left = paths(imgs)                                     # a name whose inode cannot be read is in the view too
    except Refused:
        try:
            left = paths(imgs, replay=False)                   # where Linux does not come back from the replay, the view is that without the log
        except Refused:
            left = set()
    return sorted(paths(base, "file") - left)


def attempt(slugs):
    WORK.mkdir(exist_ok=True)
    (CATALOG / "designs").mkdir(exist_ok=True)
    rules, bad, n = case_rules(), 0, 0
    for s, im in tables(slugs).items():
        if slugs and not any(fnmatch.fnmatch(s, w) for w in slugs):
            continue
        n += 1
        d = im.design()
        base = base_of(d)
        if base is None:
            print(f"{s}: written untried, the build shows it")
        else:
            imgs, why = make(d, base)
            out = [why] if why else holds(im, imgs, rules)
            for x in out:
                print(f"{s}: {x}"[:600])
            bad += bool(out)
            if out:
                continue
            if im.also and s.startswith("btrfs-inv-") and not im.extra.get("refuses") and (gone := hidden(base, imgs)):
                im.extra["content"] = {**dict.fromkeys(gone), **(im.extra.get("content") or {})}
                d = im.design()
        (CATALOG / "designs" / f"{s}.json").write_text(dl.dump(d), encoding="utf-8", newline="\n")
    print(f"{n} image(s) tried, {bad} with a problem")
    return 1 if bad else 0


# ---- the tables

def rows(path):
    return list(csv.DictReader(path.open(encoding="utf-8", newline=""), delimiter="\t", quoting=csv.QUOTE_NONE)) if path.is_file() else []


def case_rules():
    out = {i: rule for _, _, cases in planned.plan().values() for i, rule in cases}
    return {**out, **{i: f"btrfs:check.broken~{i.replace('BTRFS-INV-', '')}" for i, r in load("invariants.jsonl").items() if r.get("status") != "retired"}}


def write(path, head, lines):
    path.write_text("\n".join("\t".join(x) for x in [head, *lines]) + "\n", encoding="utf-8", errors="backslashreplace", newline="\n")


def write_tables():
    write(CATALOG / "case-rules.tsv", ["id", "rule", "note"], [[i, r, ""] for i, r in sorted(case_rules().items())])
    tables()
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
    ims, out = tables(), []
    built = {p.name.split(".")[0] for p in (REPO / "images" / "btrfs").glob("*.manifest.json")}
    state = lambda s: "built" if s in built else "designed" if s in ims else "planned"  # noqa: E731
    want = {}
    for s, (how, needs, cases) in planned.plan().items():
        for i, _ in cases:
            want[i] = s
            out.append([i, s, "valid", how + (f"; needs: {needs}" if needs else ""), state(s)])
    for i, r in load("invariants.jsonl").items():
        if r.get("status") == "retired":
            continue
        bs = r["break"] if isinstance(r["break"], list) else [r["break"]]
        for k, b in enumerate(bs):
            what = "; ".join(f"{e.get('structure')} {e.get('field')} = {e.get('value')}" for e in b.get("edits") or [])[:240]
            out.append([i, broken_slug(i, k), "broken", re.sub(r"\s+", " ", f"{b.get('base')}: {what}"), state(broken_slug(i, k))])
    for s, im in ims.items():
        for i in im.cases:
            if want.get(i, s) != s:
                print(f"{i}: planned on {want[i]}, designed on {s}")
        for i in [i for i, x in want.items() if x == s and i not in im.cases]:
            print(f"{i}: planned on {s}, not in its design")
    recs = set(load("cases.jsonl")) | set(load("invariants.jsonl"))
    have = {x[0] for x in out}
    print(f"without an image: {' '.join(sorted(recs - have)) or 'none'}; unknown: {' '.join(sorted(have - recs)) or 'none'}")
    out.sort()
    write(CATALOG / "fixture-plan.tsv", ["id", "image", "form", "how", "state"], out)
    images = collections.defaultdict(list)
    for x in out:
        images[x[1]].append(x)
    md = ["# Btrfs fixture plan", "", "Generated by `make-designs.py plan`; do not edit by hand. The valid forms are packed by what one volume can hold (`planned.py`); one image for each broken form.", ""]
    for form in ("valid", "broken"):
        some = {k: v for k, v in sorted(images.items()) if v[0][2] == form}
        md += [f"## {form.capitalize()}: {len(some)} images", "", "| Image | Cases | How | State |", "|---|---|---|---|"]
        md += [f"| {k} | {', '.join(x[0].replace('BTRFS-', '') for x in v)} | {v[0][3].replace('|', '/')} | {v[0][4]} |" for k, v in some.items()] + [""]
    (CATALOG / "fixture-plan.md").write_text("\n".join(md), encoding="utf-8", errors="backslashreplace", newline="\n")
    print(dict(collections.Counter(v[0][2] + " " + v[0][4] for v in images.values())))


def readmes():
    n = 0
    for s, im in tables().items():
        p = REPO / "images" / "btrfs" / f"{s}.readme.md"
        text = p.read_text(encoding="utf-8") if p.is_file() else ""
        if "<fill" not in text:
            continue
        said = im.purpose[:1].upper() + im.purpose[1:].rstrip(".") + "."
        if s.startswith("btrfs-inv-"):
            said = f"This does not hold here: {load('invariants.jsonl')[next(iter(im.cases))]['rule'].rstrip('.')}."
        if len(im.cases) == 1:
            said += f" What a careless reader does with it: {next(iter(im.cases.values())).shows.rstrip('.')}."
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
