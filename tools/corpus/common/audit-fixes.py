#!/usr/bin/env python3
"""Turn a wave's confirmed audit findings into fix units and a list of missing forms (corpus-audit, a wave, step 6).

Usage, from the repository root:
    python tools/corpus/common/audit-fixes.py --fs <fs> --wave <n> [--per-unit 10] [--model sonnet] [--dry-run]

Reads .corpus-work/<fs>/audit/wave-<n>/judge/batch-*.jsonl (the groups and their findings) and verdicts-*.jsonl (after any third
judge's ruling replaced the first). A confirmed group whose findings name records (`record`, or `records`) gives each record a
ruling {group, severity, error_type, why, evidence, fix, problems}; a confirmed group of kind `missing` goes to
.corpus-work/<fs>/audit/wave-<n>/missing.jsonl (one line per group: the ruling, the findings' sources and problems, and the records
they named as nearest) for the step that owns new records. Records of cases.jsonl, invariants.jsonl and writer-recipes.jsonl go to units of steps
`audit-fix-cases`, `audit-fix-invariants` and `audit-fix-writer-recipes` (each with its kind's gates in run-plan.json; --kinds
limits the files queued), about --per-unit records each, grouped by feature: `driver.py add --kind fix --fix-list --before` makes each unit (its `--before`
holds only the unit's listed records: <wave>/before-<unit>.jsonl), then this script writes its `rulings.jsonl` and its brief
(corpus-audit fix-brief.md, filled). Before anything is queued, every step to queue must be in run-plan.json with a `gates` list
(else exit 2, nothing queued); a unit the queue already has is skipped, so a rerun queues only the rest. A record named by a
confirmed group that is not live in the catalog is listed, not queued. A group in the optional
wave-<n>/left-out.tsv (`<group><TAB><reason>`: a confirmed finding that gets no record or fix, corpus-audit step 6) goes nowhere; an
unknown group there is an error. A group in the optional wave-<n>/targets.tsv (`<group><TAB><record>[<TAB><scope>]`: its fix changes that
live record, no new one) becomes a ruling on that record; the scope, if any, limits the fix (`scope` in the ruling). Prints one line. Exit 2 on bad input. Python 3.9+, stdlib only.
"""
import argparse
import collections
import glob
import json
import subprocess
import sys
from pathlib import Path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fs", required=True)
    ap.add_argument("--wave", required=True, type=int)
    ap.add_argument("--per-unit", type=int, default=10)
    ap.add_argument("--model", default="sonnet")
    ap.add_argument("--kinds", nargs="+", default=["cases", "invariants", "writer-recipes"],
                    choices=["cases", "invariants", "writer-recipes"], help="queue units only for these files")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    if a.per_unit < 1:
        print("audit-fixes: --per-unit must be at least 1", file=sys.stderr)
        return 2
    work = Path(f".corpus-work/{a.fs}")
    wd = work / "audit" / f"wave-{a.wave}"
    cat = Path(f"catalog/{a.fs}")
    try:
        groups = {}
        for f in sorted(glob.glob(str(wd / "judge" / "batch-*.jsonl"))):
            for l in Path(f).read_text(encoding="utf-8").splitlines():
                if l.strip():
                    g = json.loads(l)
                    groups[g["group"]] = g
        verdicts = {}
        for f in sorted(glob.glob(str(wd / "judge" / "verdicts-*.jsonl"))):
            if f.endswith(".first.jsonl"):
                continue
            for l in Path(f).read_text(encoding="utf-8").splitlines():
                if l.strip():
                    v = json.loads(l)
                    verdicts[v["group"]] = v
        live, raw = {}, {}
        for kind, fn in (("cases", "cases.jsonl"), ("invariants", "invariants.jsonl"), ("writer-recipes", "writer-recipes.jsonl")):
            if not (cat / fn).is_file():
                continue
            for l in (cat / fn).read_text(encoding="utf-8").splitlines():
                if l.strip():
                    r = json.loads(l)
                    if r.get("status") != "retired":
                        live[r["id"]] = (kind, r.get("feature") or r["id"].rsplit("-", 1)[0])
                        raw[r["id"]] = l
    except (OSError, ValueError, KeyError) as e:
        print(f"audit-fixes: {e}", file=sys.stderr)
        return 2
    if not groups or not verdicts:
        print(f"audit-fixes: no groups or no verdicts in {wd / 'judge'}", file=sys.stderr)
        return 2

    rulings = collections.defaultdict(list)
    missing, gone, unjudged = [], set(), 0
    lo = wd / "left-out.tsv"
    left = {l.split("\t")[0] for l in lo.read_text(encoding="utf-8").splitlines() if l.strip()} if lo.is_file() else set()
    if left - set(groups):
        print(f"audit-fixes: left-out.tsv names unknown groups: {', '.join(sorted(left - set(groups)))}", file=sys.stderr)
        return 2
    tg = wd / "targets.tsv"
    target = {l.split("\t")[0]: (l.split("\t") + [""])[1:3] for l in tg.read_text(encoding="utf-8").splitlines() if l.strip()} if tg.is_file() else {}
    if set(target) - set(groups):
        print(f"audit-fixes: targets.tsv names unknown groups: {', '.join(sorted(set(target) - set(groups)))}", file=sys.stderr)
        return 2
    for gid, g in groups.items():
        v = verdicts.get(gid)
        if v is None:
            unjudged += 1
            continue
        if v.get("verdict") != "confirmed" or gid in left:
            continue
        fs_ = g.get("findings") or []
        recs = []
        for x in fs_:
            for r in ([x["record"]] if x.get("record") else []) + list(x.get("records") or []):
                if r and r not in recs:
                    recs.append(r)
        ruling = {"group": gid, "severity": v.get("severity"), "error_type": v.get("error_type"), "why": v.get("why"),
                  "evidence": v.get("evidence"), "fix": v.get("fix"),
                  "problems": [{"source": x.get("source"), "quote": x.get("quote"), "problem": x.get("problem")} for x in fs_]}
        if gid in target:
            recs = [target[gid][0]]
            if target[gid][1]:
                ruling["scope"] = target[gid][1]
        elif any(x.get("kind") == "missing" for x in fs_):
            missing.append(dict(ruling, near=recs))
            continue
        for r in recs:
            if r in live:
                rulings[r].append(ruling)
            else:
                gone.add(r)

    units = []
    for kind in a.kinds:
        ids = sorted((r for r in rulings if live[r][0] == kind), key=lambda r: (live[r][1], r))
        for i in range(0, len(ids), a.per_unit):
            units.append((kind, f"wave-{a.wave}-{kind}-{i // a.per_unit + 1}", ids[i:i + a.per_unit]))

    queued = set()
    if not a.dry_run:
        try:
            plan = json.loads((work / "run-plan.json").read_text(encoding="utf-8-sig")).get("steps", {})
            state = json.loads((work / "driver" / "state.json").read_text(encoding="utf-8-sig"))["units"]
        except (OSError, ValueError, KeyError) as e:
            print(f"audit-fixes: {e}", file=sys.stderr)
            return 2
        nogate = [f"audit-fix-{k}" for k in a.kinds if not isinstance(plan.get(f"audit-fix-{k}", {}).get("gates"), list)]
        if nogate:
            print(f"audit-fixes: run-plan.json has no step with a `gates` list for: {', '.join(nogate)}; nothing queued", file=sys.stderr)
            return 2
        queued = {f"audit-fix-{k}/{unit}" for k, unit, _ in units} & set(state)
        (wd / "missing.jsonl").write_text("".join(json.dumps(m, ensure_ascii=False) + "\n" for m in missing),
                                          encoding="utf-8", newline="\n")
        tmpl = Path(".claude/skills/corpus-audit/fix-brief.md").read_text(encoding="utf-8")
        for kind, unit, ids in units:
            if f"audit-fix-{kind}/{unit}" in queued:
                continue
            lst = wd / f"fix-list-{unit}.txt"
            lst.write_text("".join(i + "\n" for i in ids), encoding="utf-8", newline="\n")
            before = wd / f"before-{unit}.jsonl"
            before.write_text("".join(raw[i] + "\n" for i in ids), encoding="utf-8", newline="\n")
            folder = work / f"audit-fix-{kind}" / unit
            p = subprocess.run([sys.executable, "tools/corpus/common/driver.py", "--fs", a.fs, "add", "--kind", "fix",
                                "--step", f"audit-fix-{kind}", "--area", "all", "--unit", unit, "--brief",
                                (folder / "brief.md").as_posix(), "--model", a.model, "--fix-list", str(lst),
                                "--before", before.as_posix()], capture_output=True, text=True)
            if p.returncode != 0:
                print(f"audit-fixes: driver add {unit}: {p.stderr.strip() or p.stdout.strip()}", file=sys.stderr)
                return 2
            folder.mkdir(parents=True, exist_ok=True)
            (folder / "rulings.jsonl").write_text(
                "".join(json.dumps(dict(r, record=i), ensure_ascii=False) + "\n" for i in ids for r in rulings[i]),
                encoding="utf-8", newline="\n")
            (folder / "brief.md").write_text(tmpl.replace("{unit}", unit).replace("{fs}", a.fs)
                                             .replace("{folder}", folder.as_posix())
                                             .replace("{kind}", "recipes" if kind == "writer-recipes" else kind),
                                             encoding="utf-8", newline="\n")
    print(f"audit-fixes wave {a.wave}: {len(rulings)} record(s) in {len(units) - len(queued)} fix unit(s)"
          + (f" ({len(queued)} already queued, skipped)" if queued else "") + f", {len(missing)} missing form(s)"
          + (f", {len(left)} left out" if left else "")
          + (f", {len(gone)} record(s) not live: {', '.join(sorted(gone))}" if gone else "")
          + (f", {unjudged} group(s) unjudged" if unjudged else "") + (" (dry run)" if a.dry_run else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
