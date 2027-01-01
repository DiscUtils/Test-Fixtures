#!/usr/bin/env python3
"""Try a design in scratch: build it, tally it, observe it, and say what is wrong. Nothing under images/ or in the image store changes;
the design of a broken form gets the `accepted` lines that explained() finds.

Usage (from the repository root, on Windows or in WSL as root):
  python .claude/skills/corpus-xfs/scripts/try-design.py SLUG           catalog/xfs/designs/<slug>.json, in a copy of the repository
  python .claude/skills/corpus-xfs/scripts/try-design.py --facts SLUG [PATH]   the last try's facts of the objects under PATH, or of the volume
  python .claude/skills/corpus-xfs/scripts/try-design.py --final SLUG   the real build, tools/corpus/phase2/build-design.sh
Prints one line per problem, one per case, then `try <slug>: clean` or `try <slug>: NOT CLEAN`. `expected` is the record's result: a
difference is no fault of the design by itself. What to look at is left in .corpus-work/xfs/tries/<slug>/: build.log, facts.json (the
tally's facts, which the rules are tested on), observation.json, view.jsonl. At most two builds ($XFS_SLOTS) run at a time; the next waits.
Exit 0 clean, 1 not clean, 2 could not run."""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "tools" / "corpus" / "common"))
import fixturelib as fl  # noqa: E402
SCRATCH = "/root/xfs-try"
SLOTS = int(os.environ.get("XFS_SLOTS", 2))


def slot():
    """An open file that holds one of the build slots until this process ends."""
    import fcntl
    os.makedirs(SCRATCH, exist_ok=True)
    while True:
        for n in range(SLOTS):
            f = open(f"{SCRATCH}/slot-{n}", "w")
            try:
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
                return f
            except OSError:
                f.close()
        time.sleep(3)


def final(slug):
    r = subprocess.run(["nice", "-n", "19", "bash", "tools/corpus/phase2/build-design.sh", slug], cwd=ROOT, stderr=subprocess.STDOUT)
    if r.returncode:
        return r.returncode
    w = subprocess.run(["nice", "-n", "19", "python3", ".claude/skills/corpus-xfs/scripts/wrong-readers.py", slug], cwd=ROOT)
    if w.returncode:
        print(f"{slug}: NOT CLEAN")
    return w.returncode


def breaks(design):
    """Whether the design edits the image by a break file."""
    return '"$BREAK"' in design.read_text(encoding="utf-8")


def explained(slug, repo, design, run):
    """For a broken form: when the right reader, which makes Linux's checks, shows the image as Linux does, what the dump and the tally find beside
    Linux's view is the break, and so is each other line that nobody expects: files that Linux no longer shows, the kernel's report, a reader or checker word
    that the record does not have. They go into the design as `accepted`, here and in the repository; True when there were some."""
    if run("the right reader differs from Linux", ".claude/skills/corpus-xfs/scripts/against-linux.py", "-s", slug).returncode:
        return False
    d = json.loads(design.read_text(encoding="utf-8"))
    stale = any('"crc": "stale"' in w for s in d["steps"] for w in s.get("argv", ()) if s.get("where") == "host")
    look = lambda *argv: subprocess.run(["nice", "-n", "19", "python3", *argv], cwd=repo, env={**os.environ, "CORPUS_IMAGE_STORE": str(repo.parent / "store")}, stdout=subprocess.PIPE,  # noqa: E731
                                        stderr=subprocess.STDOUT, text=True, errors="replace").stdout
    new, had = [], [x["text"] for x in d.get("accepted", ())]
    if re.match(r"xfs-\w+-log-", slug) and not stale:
        new += [(re.sub(r"^.*?(?=wrong checksum)", "", x), "the break: this record of the log is not as the driver wrote it") for x in look("tools/corpus/common/tally.py", "checksums", slug).splitlines()[1:] if "xfs:log." in x]
    if stale:
        new += [(x, "the break leaves this checksum wrong") for x in look("tools/corpus/common/tally.py", "checksums", slug).splitlines()[1:]]
    paths = sorted(set(re.findall(r'disagreement: \{"path": "((?:[^"\\]|\\.)*)"', look("tools/corpus/phase2/observe.py", slug, "--unexpected"))))
    texts = ['"path": "' + os.path.commonprefix(paths)] if len(paths) > 4 else [f'"path": "{p}"' for p in paths]
    new += [(x, "the break: the dump reads on where Linux, and the right reader, stop") for x in texts]
    said = look("tools/corpus/phase2/observe.py", slug, "--unexpected").splitlines()
    lost = sorted({m[1] for x in said for m in [re.search(r"(content of (?:/cases/[^/]+/|/[^/:]*[/:]))", x)] if m})   # one text for all of a folder
    new += [(x, "the engine names a file that `fill` makes in the root with two slashes; the view has it with one" if x == "content of //" else
             "the break: Linux shows these files otherwise than the build wrote them, and the right reader does too") for x in lost]
    new += [(x, "the break: what the pinned kernel or checker answers to this image") for x in sorted({m[1] for y in said for m in [re.search(r"((?:reader|checker) word of XFS-\S+: [a-z-]+)", y)] if m})]
    new += [(x, "the break: the kernel's report of it") for x in sorted({m[1] for y in said for m in [re.match(r"(kernel \(\w+\): )", y)] if m})]
    new = [{"text": x, "reason": why} for x, why in new if not any(h in x for h in had)]
    if new:
        for f in (design, ROOT / design.relative_to(repo)):
            d = json.loads(f.read_text(encoding="utf-8"))
            d["accepted"] = [*d.get("accepted", ()), *new]
            f.write_text(json.dumps(d, indent=1, ensure_ascii=False), encoding="utf-8", newline="\n")
        f = repo / ".corpus-work" / "xfs" / "observe" / f"{slug}.observation.json"   # what the final build's observation will accept
        obs = json.loads(f.read_text(encoding="utf-8"))
        obs["unexpected"] = [x for x in obs.get("unexpected") or [] if not any(a["text"] in x for a in new)]
        f.write_text(json.dumps(obs), encoding="utf-8")
    return bool(new)


def bring_base(design, repo, store):
    """What a design with "base_fixture" starts from, for the scratch copy: the manifests and build records of the base and of the owners of its images
    in the repository copy `repo`, and links to the stored images, those that a step names too, in `store`."""
    d = json.loads(design.read_text(encoding="utf-8"))
    if "base_fixture" not in d:
        return
    images, base = ROOT / "images" / "xfs", d["base_fixture"]
    manifest = images / f"{base}.manifest.json"
    if not manifest.is_file():
        return   # the build says it
    names = {e["file"] for e in json.loads(manifest.read_text(encoding="utf-8"))["images"]} | set(re.findall(r"xfs-[a-z0-9-]+-img\d+\.vhdx", json.dumps(d["steps"])))
    for slug in {base, *map(fl.image_owner, names)}:
        for f in (images / f"{slug}.manifest.json", images / f"{slug}.build.json"):
            if f.is_file():
                shutil.copy(f, repo / "images" / "xfs" / f.name)
    (store / "xfs").mkdir(parents=True, exist_ok=True)
    for name in names:
        stored = fl.image_dir("xfs") / name
        if fl.is_kept(stored):
            (store / "xfs" / fl.kept(stored).name).symlink_to(fl.kept(stored).resolve())


def trial(slug):
    work, out = Path(SCRATCH) / slug, ROOT / ".corpus-work" / "xfs" / "tries" / slug
    for d in (work, out):
        shutil.rmtree(d, ignore_errors=True)
        d.mkdir(parents=True)
    repo = work / "repo"
    for part in ("tools/corpus", ".claude/skills", "catalog/xfs", "schemas"):
        shutil.copytree(ROOT / part, repo / part, ignore=shutil.ignore_patterns("__pycache__", "traces", "tests"))
    (repo / "images" / "xfs").mkdir(parents=True)
    env = {**os.environ, "CORPUS_IMAGE_STORE": str(work / "store"), "CORPUS_UNPACK_DIR": str(work)}
    design = repo / "catalog" / "xfs" / "designs" / f"{slug}.json"
    bring_base(design, repo, work / "store")
    log, bad = open(out / "build.log", "w", encoding="utf-8"), []

    def run(what, *argv):
        since = time.time()
        r = subprocess.run(["nice", "-n", "19", "python3", *argv], cwd=repo, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
        log.write(f"$ {' '.join(argv)}\n{r.stdout}(exit {r.returncode}, {time.time() - since:.1f} s)\n")
        log.flush()
        if r.returncode:
            bad.append(f"{what}: " + " / ".join(r.stdout.strip().splitlines()[-6:])[-1500:])
        return r

    common, images = "tools/corpus/common/", repo / "images" / "xfs"
    run("no line in \"shows\"", "tools/corpus/phase2/exposes.py", slug)
    ok = not run("new-fixture", common + "new-fixture.py", "xfs", slug).returncode
    ok = ok and not run("build", "tools/corpus/phase2/build.py", slug, "--packing", str(design), "--work", str(work / "b")).returncode
    ok = ok and not run("tally", common + "tally.py", "fixture", slug).returncode
    built = ok
    if ok:
        img = work / "store" / "xfs" / f"{slug}-img0.vhdx"
        run("facts", common + "tally.py", "image", str(img), "--fs", "xfs", "--out", str(out / "facts.json"))
        run("the tally misses a case", common + "tally.py", "aimed", slug)
        run("a wrong checksum no case explains", common + "tally.py", "checksums", slug)
        ok = not run("observe", common + "regen-fixture.py", "xfs", slug, "--packing", str(design), "--work", str(work / "o")).returncode
        size = sum(p.stat().st_size for p in (work / "store" / "xfs").glob(f"{slug}-img*")) >> 20
        print(f"images: {size} MB stored")
    if ok and breaks(design) and explained(slug, repo, design, run):
        bad[:] = [x for x in bad if not x.startswith("a wrong checksum")]
        run("a wrong checksum no case explains", common + "tally.py", "checksums", slug)
    if ok:
        run("a case's form is somewhere else", common + "tally.py", "elsewhere", slug)
        run("nobody expects", "tools/corpus/phase2/observe.py", slug, "--unexpected")
        obs = repo / ".corpus-work" / "xfs" / "observe" / f"{slug}.observation.json"
        shutil.copy(obs, out / "observation.json")
        for p in images.glob(f"{slug}*view.jsonl"):
            shutil.copy(p, out / p.name[len(slug) + 1:])
        want = {}
        for line in (repo / "catalog" / "xfs" / "cases.jsonl").read_text(encoding="utf-8").splitlines():
            if line.strip():
                r = json.loads(line)
                want[r["id"]] = r.get("expected") or {}
        cases = json.loads(obs.read_text(encoding="utf-8"))["cases"]
        same = [c for c, v in cases.items() if v.get("checker") == "fix-no-loss"]
        if same and len(cases) > 1:
            print(f"look: xfs_repair changes this volume, one verdict for all cases: does it have a line about each of {', '.join(same)}? If not, they may not share the image")
        for c, v in cases.items():
            word = want.get(c, {}).get("result")
            print(f"{c}\tat {v.get('tally')}\treader {v.get('reader')} (expected {word})\tchecker {v.get('checker', 'unchecked')}")
    if ok:
        r = run('a "shows" line is not true', ".claude/skills/corpus-xfs/scripts/wrong-readers.py", slug)
        print(r.stdout.strip().splitlines()[-1])
    undo = next((work / "b").rglob("*.undo.json"), None) if built else None   # only a design with `$BREAK` leaves one
    if undo:   # also when Linux could not be asked: what the readers return is known all the same
        keep = out / "store"   # prove-break.py --store reads the image again without a build
        keep.mkdir()
        for p in [undo, images / f"{slug}.build.json", *(work / "store" / "xfs").glob(f"{slug}-img*")]:
            shutil.copy(p, keep / ("undo.json" if p == undo else p.name))
        p = run("no proof", ".claude/skills/corpus-xfs/scripts/prove-break.py", slug, "--undo", str(undo), "--out", str(out / "proof.json"))
        print(p.stdout.strip().splitlines()[-1] if p.stdout.strip() else "proof: nothing said")
    log.close()
    shutil.rmtree(work, ignore_errors=True)
    for x in bad:
        print(x)
    print(f"try {slug}: " + ("NOT CLEAN" if bad or not ok else "clean"))
    return 1 if bad or not ok else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--final", action="store_true")
    ap.add_argument("--facts", action="store_true")
    ap.add_argument("slug")
    ap.add_argument("path", nargs="?")
    a = ap.parse_args()
    if not re.fullmatch(r"xfs-[a-z0-9-]+", a.slug) or not (ROOT / "catalog" / "xfs" / "designs" / f"{a.slug}.json").is_file():
        print(f"error: no design {a.slug}", file=sys.stderr)
        return 2
    if a.facts:
        f = ROOT / ".corpus-work" / "xfs" / "tries" / a.slug / "facts.json"
        if not f.is_file():
            print(f"error: no try of {a.slug} got as far as its facts", file=sys.stderr)
            return 2
        got = json.loads(f.read_text(encoding="utf-8"))
        inside = [o for o in got["objects"] if a.path and (o["path"] + "/").startswith(a.path.rstrip("/") + "/")]
        for o in inside if a.path else [got["volume"]]:
            print(o.get("path", "volume"), " ".join(f"{k.replace('xfs:', '')}={v}" for k, v in sorted(o.items()) if k != "path"))
        if a.path and not inside:
            print(f"nothing at {a.path}")
        return 0
    if os.name == "nt":
        here = re.sub(r"^([A-Za-z]):", lambda m: "/mnt/" + m[1].lower(), Path(__file__).resolve().as_posix())
        r = subprocess.run(["wsl.exe", "-d", "Ubuntu", "-u", "root", "-e", "python3", here, *sys.argv[1:]], stdin=subprocess.DEVNULL,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, creationflags=subprocess.CREATE_NO_WINDOW)
        sys.stdout.buffer.write(r.stdout.replace(b"\0", b""))
        return r.returncode
    os.environ["PATH"] = "/opt/corpus/tools/xfsprogs-7.3.0/sbin:" + os.environ["PATH"]
    os.chdir(ROOT)
    held = slot()
    try:
        if a.final:
            return final(a.slug)
        return trial(a.slug)
    finally:
        held.close()


if __name__ == "__main__":
    sys.exit(main())
