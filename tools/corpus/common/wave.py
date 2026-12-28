#!/usr/bin/env python3
"""Close one wave of a driver step by script: gate, merge, sibling scan, commit, sample, progress line. Prints one status line.

Usage, from the repository root:
    python tools/corpus/common/wave.py --fs <fs> --step S --into catalog/<fs>/<file>.jsonl --message TEXT
           [--work .corpus-work/<fs>] [--every 4] [--whole] [--no-commit] [--trailer LINE]

  1. `driver.py merge-ready --step S`; refused -> `wave S: not ready: <reason>`, exit 1.
  2. merge.py over the step's done produce/fix/settle units (dispute units included) that have no MERGED file and whose gates did
     not fail, in creation order (a produce before its fix, settle and rework units); then `relink-retired.py` over cases.jsonl and
     invariants.jsonl with `--tsv catalog/<fs>/variation.tsv` (merge.py relinks only the file it merged).
  3. sibling-scan.py catalog/<fs> --since <commit of the step's previous wave, else HEAD before the merge>; hits are written to
     <work>/<S>/wave-<n>.siblings.txt.
  4. unless --no-commit: git add catalog/<fs>; git commit "<fs> S wave <n>: <message>" (nothing staged: no commit), ending in the
     run plan's `trailer` (or --trailer) when there is one, such as a Co-Authored-By line.
  5. `driver.py sample --step S --every N` when the step's plan has "review": "sample"; `--whole` instead on the step's
     first wave, or when --whole is given (the measured correction rate is 10% or more).
  6. one line appended to <work>/PROGRESS.md and printed:
     `- <date time> S wave <n>: merged <u> unit(s), <r> record(s), commit <short>, sibling hits <h>, sampled <m>[, turns median <t>,
     over 1.5x <k> (units)]; next: <status line>`. Turns come from each unit's run.json (dispatch.py); the per-unit list goes to
     <work>/<S>/wave-<n>.turns.tsv, so the next wave's briefs in an area whose units ran long can be cut smaller (SI-104).
<work>/<S>/waves.json lists the waves (wave, commit, units, records, siblings, sampled). The output of every tool goes to
<work>/<S>/wave-<n>.log, never to the terminal. Exit 0 closed, 1 refused or failed. Python 3.9+, stdlib only.
"""
import argparse
import json
import re
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
MERGEABLE = ("produce", "fix", "settle")


def run(cmd, log):
    """run a command, append its output to the wave log, return the CompletedProcess"""
    p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    with open(log, "a", encoding="utf-8") as fh:
        fh.write(f"$ {' '.join(map(str, cmd))}\nexit {p.returncode}\n{p.stdout}{p.stderr}\n")
    return p


def one_line(text):
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    return re.sub(r"^refused: ", "", lines[0] if lines else "no reason given")[:300]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--fs", required=True)
    ap.add_argument("--step", required=True)
    ap.add_argument("--into", required=True)
    ap.add_argument("--message", required=True)
    ap.add_argument("--work")
    ap.add_argument("--every", type=int, default=4)
    ap.add_argument("--whole", action="store_true")
    ap.add_argument("--no-commit", action="store_true")
    ap.add_argument("--trailer")
    a = ap.parse_args(argv)
    work, S = Path(a.work or f".corpus-work/{a.fs}"), a.step
    drv = [sys.executable, str(HERE / "driver.py"), "--fs", a.fs, "--work", str(work)]
    p = subprocess.run(drv + ["merge-ready", "--step", S], capture_output=True, text=True)
    if p.returncode:
        print(f"wave {S}: not ready: {one_line(p.stderr or p.stdout)}")
        return 1
    state = json.loads((work / "driver" / "state.json").read_text(encoding="utf-8"))
    sdir = work / S
    sdir.mkdir(parents=True, exist_ok=True)
    wf = sdir / "waves.json"
    waves = json.loads(wf.read_text(encoding="utf-8")) if wf.is_file() else []
    n = len(waves) + 1
    log = sdir / f"wave-{n}.log"
    failed_gate = {d for g in state["units"].values() if g["kind"] == "gate" and g["status"] == "failed" for d in g["deps"]}
    units = sorted((u for u in state["units"].values() if u["step"] == S and u["kind"] in MERGEABLE and u["status"] == "done"
                    and u["id"] not in failed_gate and (work / S / u["unit"] / "out.jsonl").is_file()
                    and not (work / S / u["unit"] / "MERGED").is_file()), key=lambda u: u["created"])
    dirs = [work / S / u["unit"] for u in units]
    recs = sum(1 for d in dirs for l in (d / "out.jsonl").read_text(encoding="utf-8").splitlines() if l.strip())
    head = run(["git", "rev-parse", "HEAD"], log).stdout.strip()
    since = next((w["commit"] for w in reversed(waves) if w.get("commit")), head)
    if dirs:
        p = run([sys.executable, str(HERE / "merge.py"), "--fs", a.fs, "--into", a.into, "--work", str(work), "--step", S]
                + [str(d) for d in dirs], log)
        if p.returncode:
            print(f"wave {S}: merge failed (exit {p.returncode}): {one_line(p.stderr)}; see {log}")
            return 1
        # merge.py relinks only the file it merged: a retired record's links in the other catalog file and in the variation table
        # move to its `moved_to` too
        cat = Path("catalog") / a.fs
        files = [str(cat / f) for f in ("cases.jsonl", "invariants.jsonl") if (cat / f).is_file()]
        tsv = [str(cat / "variation.tsv")] if (cat / "variation.tsv").is_file() else []
        if files:
            p = run([sys.executable, str(HERE / "relink-retired.py"), *files] + (["--tsv", *tsv] if tsv else []), log)
            if p.returncode:
                print(f"wave {S}: relink-retired failed (exit {p.returncode}): {one_line(p.stderr or p.stdout)}; see {log}")
                return 1
    hits, sc = 0, run([sys.executable, str(HERE / "sibling-scan.py"), f"catalog/{a.fs}", "--since", since, "--verbose"], log)
    (sdir / f"wave-{n}.siblings.txt").write_text(sc.stdout, encoding="utf-8")
    if sc.returncode:
        print(f"wave {S}: sibling-scan failed (exit {sc.returncode}); see {log}")
    hits = sum(1 for l in sc.stdout.splitlines() if l.startswith("removed from"))
    commit = None
    if not a.no_commit:
        trailer = a.trailer or json.loads((work / "run-plan.json").read_text(encoding="utf-8")).get("trailer")
        run(["git", "add", f"catalog/{a.fs}"], log)
        if run(["git", "diff", "--cached", "--quiet", "--", f"catalog/{a.fs}"], log).returncode:
            p = run(["git", "commit", "-m", f"{a.fs} {S} wave {n}: {a.message}", *(["-m", trailer] if trailer else []), "--", f"catalog/{a.fs}"], log)
            if p.returncode:
                print(f"wave {S}: commit failed (exit {p.returncode}): {one_line(p.stderr or p.stdout)}; see {log}")
                return 1
            commit = run(["git", "rev-parse", "HEAD"], log).stdout.strip()
    sampled = 0
    if state["plan"].get("steps", {}).get(S, {}).get("review") == "sample":
        whole = a.whole or not waves   # the step's first wave is re-reviewed whole (SI-100 item 3)
        p = run(drv + ["sample", "--step", S] + (["--whole"] if whole else ["--every", str(a.every)]), log)
        m = re.search(r"sampled (\d+) of", p.stdout)
        if p.returncode or not m:
            print(f"wave {S}: sample failed (exit {p.returncode}): {one_line(p.stderr or p.stdout)}; see {log}")
            return 1
        sampled = int(m.group(1))
    # turns per unit, from run.json that dispatch.py writes (SI-104 item 2): units above 1.5x the wave's median are listed
    turns = {}
    for d in dirs:
        try:
            t = json.loads((d / "run.json").read_text(encoding="utf-8")).get("turns")
        except (OSError, ValueError):
            t = None
        if isinstance(t, int):
            turns[d.name] = t
    tline = ""
    if turns:
        med = sorted(turns.values())[len(turns) // 2]
        over = sorted((u for u, t in turns.items() if t > 1.5 * med), key=lambda u: -turns[u])
        (sdir / f"wave-{n}.turns.tsv").write_text("unit\tturns\n" + "".join(f"{u}\t{t}\n" for u, t in sorted(turns.items())),
                                                  encoding="utf-8")
        tline = f", turns median {med}, over 1.5x {len(over)}" + (f" ({', '.join(over[:5])})" if over else "")
    waves.append(dict(wave=n, commit=commit, units=len(dirs), records=recs, siblings=hits, sampled=sampled, t=time.time(),
                      turns=turns or None))
    wf.write_text(json.dumps(waves, indent=1), encoding="utf-8")
    st = subprocess.run(drv + ["status", "--short"], capture_output=True, text=True).stdout.splitlines()
    nxt = next((l for l in st if l.startswith(S + " ")), st[0] if st else "no status")
    line = (f"- {time.strftime('%Y-%m-%d %H:%M')} {S} wave {n}: merged {len(dirs)} unit(s), {recs} record(s), "
            f"commit {commit[:8] if commit else 'none'}, sibling hits {hits}, sampled {sampled}{tline}; next: {nxt}")
    with open(work / "PROGRESS.md", "a", encoding="utf-8") as fh:
        fh.write(line + "\n")
    print(line)
    return 0


if __name__ == "__main__":
    sys.exit(main())
