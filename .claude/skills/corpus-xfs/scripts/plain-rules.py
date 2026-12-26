#!/usr/bin/env python3
"""The case rules that a plain volume meets: such a rule would count a case as held where nothing was made for it.

The plain volumes are made in a temporary folder: v5 with the defaults, v5 without a metadata directory, and v4; each as mkfs.xfs
leaves it, after the driver wrote one file in one directory (clean), and the same cut off by a shutdown (dirty log). Every rule is
tried on all nine, not only those of edits as in rule-check.py. The `plain` rows of catalog/xfs/rule-ok.tsv list the cases whose form a
plain volume rightly has.

Usage (in WSL as root, from the repository root, the pinned xfsprogs on PATH): plain-rules.py [--facts DIR] [--list]
    --facts DIR: keep the volumes' facts there, or read them when they are there (no volume is made then)
    --list: every rule a plain volume meets, also the allowed ones
Exit 1 when a rule without such a row is met, or a row is met by none."""
import argparse
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT / "tools" / "corpus" / "common"))
import tally  # noqa: E402
import tally_xfs as tx  # noqa: E402

KINDS = {"v5": [], "v5-metadir0": ["-m", "metadir=0"], "v4": ["-m", "crc=0"]}
VM = ["/opt/corpus/vm/vm-run.sh", "--kernel", "7.3-all", "--smp", "1"]
JOB = """export PATH=$1:/usr/sbin:/usr/bin:/sbin:/bin; mount -t devtmpfs dev /dev; mkdir -p /run/m
for d in /dev/vda /dev/vdb /dev/vdc; do
  mount -t xfs $d /run/m || exit 4
  mkdir /run/m/folder; echo plain >/run/m/folder/file; sync -f /run/m
  if [ $2 = dirty ]; then echo more >/run/m/folder/second; xfs_io -c fsync /run/m/folder/second; xfs_io -x -c 'shutdown -f' /run/m; fi
  umount /run/m || exit 5
done; echo plain-job-done"""


def volumes(folder):
    """{name: facts} of the nine volumes, made in `folder`."""
    out = {}
    sbin = subprocess.run("dirname $(command -v mkfs.xfs)", shell=True, capture_output=True, text=True, check=True).stdout.strip()
    (folder / "job.sh").write_text(JOB, encoding="utf-8", newline="\n")
    for state in ("fresh", "used", "dirty"):
        disks = []
        for kind, opts in KINDS.items():
            img = folder / f"{kind}-{state}.img"
            with open(img, "wb") as f:
                f.truncate(300 << 20)
            subprocess.run(["mkfs.xfs", "-q", "-f", *opts, str(img)], check=True)
            disks.append(img)
        if state != "fresh":
            r = subprocess.run([*VM, *[x for d in disks for x in ("--disk", str(d))], "--", "sh", str(folder / "job.sh"), sbin, state],
                               capture_output=True, text=True, errors="replace")
            if "plain-job-done" not in r.stdout:
                sys.exit(f"plain-rules: the VM job failed: {(r.stdout + r.stderr)[-600:]}")
        for img in disks:
            facts = tx.facts(str(img))
            want = "dirty" if state == "dirty" else "clean"
            if facts["errors"] or facts["volume"].get("xfs:log.state") != want:
                sys.exit(f"plain-rules: {img.name}: log {facts['volume'].get('xfs:log.state')}, not {want}; {facts['errors'][:3]}")
            out[img.stem] = facts
            img.unlink()
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--facts", type=Path)
    ap.add_argument("--list", action="store_true")
    a = ap.parse_args()
    if a.facts and any(a.facts.glob("*.json")):
        found = {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in sorted(a.facts.glob("*.json"))}
    else:
        with tempfile.TemporaryDirectory(prefix="xfs-plain-", dir=os.environ.get("CORPUS_WORK_ROOT", "/root")) as d:
            found = volumes(Path(d))
        if a.facts:
            a.facts.mkdir(parents=True, exist_ok=True)
            for name, facts in found.items():
                (a.facts / f"{name}.json").write_text(json.dumps(facts), encoding="utf-8")
    rules = tally.load_rules("xfs")
    ok = {c for check, c in tally.rules_ok("xfs") if check == "plain"}
    met = {}
    for name, facts in found.items():
        for c, at in tally.match(facts, rules, tx.VOLUME_PREFIXES).items():
            met.setdefault(c, []).append((name, at))
    bad, idle = sorted(set(met) - ok), sorted(ok - set(met))
    for c in sorted(met) if a.list else bad:
        print(f"{c}\t{rules[c][0]}\t{' '.join(n for n, _ in met[c])}\t{met[c][0][1]}")
    for c in idle:
        print(f"{c}\tin rule-ok.tsv, met by no plain volume")
    print(f"plain-rules: {len(found)} plain volumes meet {len(met)} rules, {len(met) - len(bad)} allowed, {len(bad)} not")
    return 1 if bad or idle else 0


if __name__ == "__main__":
    sys.exit(main())
