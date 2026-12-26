#!/usr/bin/env python3
"""Run break files (breaks.md) through run-break.py as one batch, one VM at a time over all callers.

Usage (inside WSL, as root): nice -n 19 python3 run-breaks.py OUTDIR FILE...     (WORK=/root/xfs-runs/NAME; default: named after OUTDIR)
Writes OUTDIR/<id>.txt, base-<n>.txt and summary.tsv as run-break.py does. Files with the same base share one base image. A file marked "needs"
runs too when its edits are complete ("run": false in the file leaves it out). Exit code of run-break.py.
While .corpus-work/xfs/breaks/QUEUE-ONLY exists nothing is run: the files are added to queue.txt there, and `--now` runs them as one batch."""
import fcntl, json, os, shutil, subprocess, sys
from pathlib import Path

if len(sys.argv) < 3:
    sys.exit(__doc__)
hold = Path(__file__).resolve().parents[4] / ".corpus-work/xfs/breaks/QUEUE-ONLY"   # there while VMs are rationed: the files wait for one shared run (--now: this is it)
now = "--now" in sys.argv
if now:
    sys.argv.remove("--now")
out, files = Path(sys.argv[1]), sys.argv[2:]
if hold.exists() and not now:
    with open(hold.with_name("queue.txt"), "a") as q:
        q.writelines(f"{Path(f).resolve()}\n" for f in files)
    print(f"QUEUED, not run: {len(files)} files wait for one shared run of the orchestrator (one VM at a time on this machine). Do not wait and "
          "do not boot a VM another way. Write these rows with `not-run` in column 3 and `queued` in column 7, finish the rest, and end your unit.")
    sys.exit(0)
os.nice(19)
bases, exps = {}, []
for f in files:
    d = json.loads(Path(f).read_text(encoding="utf-8"))
    if d["id"] != Path(f).stem:
        sys.exit(f"{f}: id is {d['id']}")
    if d.get("run") is False:
        print(f"left out: {d['id']}")
        continue
    key = json.dumps(d["base"], sort_keys=True)
    d["base"] = bases.setdefault(key, f"b{len(bases)}")
    exps.append({k: v for k, v in d.items() if k not in ("expected", "needs", "run")} | {"view": True})
out.mkdir(parents=True, exist_ok=True)
spec = out / "batch.json"
spec.write_text(json.dumps({"bases": {n: json.loads(k) for k, n in bases.items()}, "experiments": exps}, indent=1), encoding="utf-8")
work = Path(os.environ.get("WORK") or f"/root/xfs-runs/{out.resolve().parent.name}-{out.name}")
if not str(work).startswith("/root/xfs-runs/") or work.exists():
    sys.exit(f"{work}: outside /root/xfs-runs, or there already")
work.parent.mkdir(parents=True, exist_ok=True)
with open("/root/xfs-runs/vm.lock", "w") as lock:
    fcntl.flock(lock, fcntl.LOCK_EX)
    try:
        rc = subprocess.run([sys.executable, str(Path(__file__).with_name("run-break.py")), str(spec), str(out), "--work", str(work)]).returncode
    finally:
        shutil.rmtree(work, ignore_errors=True)
print(f"run-breaks: {len(exps)} experiments on {len(bases)} bases, exit {rc}")
sys.exit(rc)
