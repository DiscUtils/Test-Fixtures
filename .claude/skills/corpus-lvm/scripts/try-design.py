#!/usr/bin/env python3
"""Runs a design's steps on scratch disks, without a fixture: for each case of the design, whether its rule holds after the steps and not
before its edit. Nothing in images/ or the image store changes.

    try-design.py DESIGN... [--work DIR] [--keep] [-v]     DESIGN: a slug of catalog/lvm/designs, or a file

In WSL as root from the repository root; one VM at a time. The steps run as build.py runs them (its run_steps), only unlogged. Prints
one line per design and one per case that is not as it should be:
  not held   the rule does not hold on the finished disks
  before     the rule held already before the case's first host step (build.py would stop there)
  elsewhere  the case has a volume, group or PV of its own and the rule holds on others only
  shared     the design says `refuses`, and the case has nothing of its own
  no rule    nothing tells whether the form is there
-v also prints where each rule holds. The facts go to .corpus-work/lvm/try/<slug>.facts.json, for
make-designs.py --adopt. --keep leaves the disks under --work (default /root/corpus-try).
Exit 1 when a design fails or a case is not as it should be."""
import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

REPO = next(p for p in Path(__file__).resolve().parents if (p / "tools" / "corpus").is_dir())
sys.path[:0] = [str(Path(__file__).resolve().parent), str(REPO / "tools" / "corpus" / "phase2"), str(REPO / "tools" / "corpus" / "common")]
import build  # noqa: E402
import contents  # noqa: E402
import envlib as el  # noqa: E402
import fixturelib as fl  # noqa: E402
import prepare as pp  # noqa: E402
import olddata  # noqa: E402
import tally as tl  # noqa: E402
import wrong  # noqa: E402


def unlogged(record, *args, case=(), check=True, extra_env=None, output=False, timeout=el.LOG_TIMEOUT):
    r = subprocess.run([str(a) for a in args], env={**el.tool_env(), **(extra_env or {})}, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       text=True, errors="surrogateescape", timeout=timeout)
    if check and r.returncode:
        raise el.Fatal(f"exit {r.returncode}: {' '.join(map(str, args))}: {r.stdout.strip()[-300:]}")
    return (r.returncode, [x for x in r.stdout.splitlines() if x.strip()]) if output else r.returncode


def nonzero(path, at):
    with open(path, "rb") as f:
        f.seek(at)
        return any(f.read(4096))


def attempt(path, work, verbose):
    fx = contents.with_stream(json.loads(path.read_text(encoding="utf-8")))
    slug, cfg = fx["slug"], fx["configuration"]
    el.use_writers(fx)
    wdir = work / slug
    shutil.rmtree(wdir, ignore_errors=True)
    wdir.mkdir(parents=True)
    el.WORK = wdir
    img = wdir / f"{slug}-img0.dd"
    for n, size in enumerate([cfg["size"]] + [d["size"] for d in cfg.get("devices") or []]):
        subprocess.run(["truncate", "-s", str(size), str(wdir / f"{slug}-img{n}.dd")], check=True)
    rules, mod = tl.load_rules("lvm"), tl.plugin("lvm")
    before, found = {}, []

    def tallied():
        return tl.file_facts(mod, img, [(p, "pv") for p in el.sibling_disks(img)])

    def check_base(cases, *_):
        cases = [c for c in cases if rules.get(c, ("-", ""))[0] != "-"]
        if cases:
            before.update(tl.held_before(tallied(), rules, mod, cases, {c: c for c in cases}))
    build.check_base, build.base_file = check_base, lambda s: wdir / "base.json"
    el.log, el.log_note, pp.fill_record = unlogged, (lambda *a, **k: None), (lambda *a, **k: None)
    try:
        build.run_steps(fx, img, None, slug)
        facts = tallied()
    except (el.Fatal, tl.Fatal, fl.Fatal) as e:
        print(f"{slug}: FAILED: {str(e)[-700:]}")
        return False
    out = REPO / ".corpus-work" / "lvm" / "try" / f"{slug}.facts.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(facts, indent=1), encoding="utf-8")
    cases = sorted({c for s in fx["steps"] for c in s.get("case") or []})
    for c in cases:
        rule = rules.get(c, ("-", ""))[0]
        if wrong.tn.old_rule(c):
            continue        # a rule's break: its edit asserts the form, and the wrong readers show it
        if rule == "-":
            found.append(f"no rule    {c}")
            continue
        where = tl.evaluate_all(tl.parse(rule), facts, mod.VOLUME_PREFIXES)
        own = mod.own_paths(c, facts["objects"])
        if where is None:
            found.append(f"not held   {c}: {rule}")
        elif isinstance(where, list) and own and not own & set(where):
            found.append(f"elsewhere  {c}: holds on {', '.join(where[:3])}, its own: {', '.join(sorted(own)[:3])}")
        if c in before:
            found.append(f"before     {c}: at {before[c]}: {rule}")
        if fx.get("refuses") is True and not own:
            found.append(f"shared     {c}")
        if verbose:
            print(f"  {c}: {where if isinstance(where, str) or where is None else ', '.join(where[:4])}")
    disks = sorted(wdir.glob("*-img*.dd"), key=lambda p: int(p.stem.rpartition("img")[2]))
    found += olddata.problems(fx, disks) + wrong.problems(fx, disks, facts)
    blocks = {p: len({at >> 20 for a, b in fl.data_ranges(p) for at in range(a, b, 4096) if nonzero(p, at)}) for p in wdir.glob("*.dd")}
    print(f"{slug}: {len(cases)} cases, {len(found)} finding(s), about {sum(blocks.values()) + 8 * len(blocks)} MiB stored ({len(blocks)} disks: 8 MiB each; blocks {sorted(blocks.values())})")
    for x in found:
        print("  " + x)
    return not found


def proven(slug):
    """The two checks of the stored images that build-design.sh does not have: old data in its place, and the claimed wrong readers."""
    bad, claims = olddata.stored(slug, Path("/root") / f"stale-{slug}"), wrong.stored(slug, Path("/root") / f"wrong-{slug}")
    lost = [f"wrong reader: {c}: {h}: {r}" for c, h, r in claims if not r.startswith("proven")]
    print(f"stale data: {'none named' if bad is None else 'in place' if not bad else 'missing'}; wrong readers: {len(claims) - len(lost)} of {len(claims)} proven")
    for x in [*(bad or []), *lost]:
        print(x)
    if bad or lost:
        print(f"{slug}: NOT CLEAN")
    return not bad and not lost


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("designs", nargs="+")
    ap.add_argument("--work", type=Path, default=Path("/root/corpus-try"))
    ap.add_argument("--keep", action="store_true")
    ap.add_argument("--final", action="store_true", help="build each with build-design.sh, then check its old data and its wrong readers on the stored images")
    ap.add_argument("-v", action="store_true")
    a = ap.parse_args()
    el.use("lvm")
    keep = el.log, el.log_note
    good = True
    for d in a.designs if a.final else ():
        if subprocess.run(["nice", "-n", "19", "bash", "tools/corpus/phase2/build-design.sh", d], cwd=REPO, stderr=subprocess.STDOUT).returncode:
            good = False
            continue
        good &= proven(d)
    if a.final:
        return 0 if good else 1
    for d in a.designs:
        p = Path(d) if d.endswith(".json") else REPO / "catalog" / "lvm" / "designs" / f"{d}.json"
        el.log, el.log_note = keep
        try:
            good &= attempt(p, a.work, a.v)
        except (el.Fatal, OSError, ValueError, KeyError, subprocess.SubprocessError) as e:
            print(f"{p.stem}: FAILED: {type(e).__name__}: {e}")
            good = False
        sys.stdout.flush()
        if not a.keep:
            shutil.rmtree(a.work / p.stem, ignore_errors=True)
    return 0 if good else 1


if __name__ == "__main__":
    sys.exit(main())
