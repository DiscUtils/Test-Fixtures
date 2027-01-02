#!/usr/bin/env python3
"""Usage of a run by step and model: units, turns, tokens and cost, from the units' runner output (for the run's report).

Usage, from the repository root:
    python tools/corpus/common/usage-report.py --fs <fs> [--out FILE]

Reads .corpus-work/<fs>/driver/state.json (each unit's step and model) and, in each unit folder, run.json (`turns`, `usage` with
input, output and cache token counts, as dispatch.py writes them, and `runner` where it is recorded) and run.out (the runner's
final JSON result: `total_cost_usd`, and `usage` where run.json has none). The `runner` column is the unit's `runner` in run.json or
in its state record, else `work` for units whose run.out shows the work-delegate wrapper (no cost there: 0), else `claude`. A unit with
no run.json usage and no run.out counts zero tokens. Writes a TSV (step, model, runner, units, turns, input, output, cache_read,
cache_write, cost_usd) to --out (default .corpus-work/<fs>/usage.tsv) with a total row per model, and prints one line. Exit 2 on bad input. Python 3.9+.
"""
import argparse
import collections
import json
import sys
from pathlib import Path


def result_of(p):
    """the last JSON object of the runner's output that carries a result (cost or token usage)"""
    best = None
    try:
        text = p.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
    for line in text.splitlines():
        line = line.strip()
        if not line.startswith("{"):
            continue
        try:
            d = json.loads(line)
        except ValueError:
            continue
        if isinstance(d, dict) and ("total_cost_usd" in d or (d.get("type") == "result")):
            best = d
    if best is None:
        try:
            d = json.loads(text)
            if isinstance(d, dict) and "total_cost_usd" in d:
                best = d
        except ValueError:
            pass
    return best


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fs", required=True)
    ap.add_argument("--out")
    a = ap.parse_args()
    work = Path(f".corpus-work/{a.fs}")
    try:
        units = json.loads((work / "driver" / "state.json").read_text(encoding="utf-8-sig"))["units"]
    except (OSError, ValueError, KeyError) as e:
        print(f"usage-report: {e}", file=sys.stderr)
        return 2
    rows = collections.defaultdict(lambda: [0, 0, 0, 0, 0, 0, 0.0])
    for uid, u in units.items():
        if u.get("kind") == "gate" or u.get("status") not in ("done", "failed", "dismissed"):
            continue
        folder = work / u["step"] / u["unit"]
        try:
            head = (folder / "run.out").read_text(encoding="utf-8", errors="replace")[:400]
        except OSError:
            head = ""
        try:
            rj = json.loads((folder / "run.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            rj = {}
        if not isinstance(rj, dict):
            rj = {}
        runner = rj.get("runner") or u.get("runner") or ("work" if "work-delegate" in head else "claude")
        r = rows[(u["step"], u.get("model") or "?", runner)]
        r[0] += 1
        try:
            r[1] += int(rj.get("turns") or 0)
        except (TypeError, ValueError):
            pass
        res = result_of(folder / "run.out")
        us = rj.get("usage") if isinstance(rj.get("usage"), dict) else (res or {}).get("usage") or {}
        if res or us:
            res = res or {}
            r[2] += int(us.get("input_tokens") or 0)
            r[3] += int(us.get("output_tokens") or 0)
            r[4] += int(us.get("cache_read_input_tokens") or 0)
            r[5] += int(us.get("cache_creation_input_tokens") or 0)
            r[6] += float(res.get("total_cost_usd") or 0)
    tot = collections.defaultdict(lambda: [0, 0, 0, 0, 0, 0, 0.0])
    for (s, m, _), r in rows.items():
        for i, v in enumerate(r):
            tot[m][i] += v
    out = Path(a.out) if a.out else work / "usage.tsv"
    lines = ["step\tmodel\trunner\tunits\tturns\tinput\toutput\tcache_read\tcache_write\tcost_usd"]
    for (s, m, rn), r in sorted(rows.items()):
        lines.append("\t".join([s, m, rn] + [str(x) for x in r[:6]] + [f"{r[6]:.2f}"]))
    for m, r in sorted(tot.items()):
        lines.append("\t".join(["TOTAL", m, "all"] + [str(x) for x in r[:6]] + [f"{r[6]:.2f}"]))
    out.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print("usage-report: " + ", ".join(f"{m} {r[0]} unit(s) {r[1]} turns ${r[6]:.2f}" for m, r in sorted(tot.items())) + f" -> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
