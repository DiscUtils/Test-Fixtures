#!/usr/bin/env python3
"""Sampled audit of a round of catalog changes (corpus-audit): draw a stratified sample, then turn verdicts into error rates.

Usage, from the repository root:
    python tools/corpus/common/audit-sample.py --fs <fs> --base <rev> [--head HEAD] [--seed <int>] [--out FILE]
        [--quota text=25,field-edit=15,status=10,build=10,variation=15] [--small 8] [--links 4]
    python tools/corpus/common/audit-sample.py --fs <fs> --rates --sample FILE --verdicts FILE

Python 3.9+ and git.

Sample mode compares catalog/<fs>/{cases,invariants,writer-recipes,ledger}.jsonl and variation.tsv at --base and --head and sorts every
changed record into a stratum by file and kind of change: added; retired-<reason>; text (only prose: scenario, notes, what, how,
logical_effect, rule, why); status; field-edit (a build changed that holds a field edit); build; other:<keys> (links and the rest,
`interacts_with` changes capped at --links since the lint mirrors them); variation rows added or changed. It samples each stratum at
random (--quota per kind; any other stratum whole up to --small) and writes --out (default .corpus-work/<fs>/audit/sample-<head>.jsonl):
one line per sampled change, `file`, `kind`, `stratum_size`, and `id` with `before`, `after` (and `moved_to_record` for a retirement),
or `row`. The strata table goes to stdout.

Rates mode reads the sample and the verdicts (one JSON line per sample line, in order: `n`, `verdict` correct|error|cannot-tell,
`severity` major|minor|null) and prints the error rate, all and major only, weighted by stratum size, with a 95% interval (finite
population correction), and the sampled errors per kind.
"""
import argparse
import json
import math
import random
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

FILES = ["cases.jsonl", "invariants.jsonl", "writer-recipes.jsonl", "ledger.jsonl"]
TEXT = {"scenario", "notes", "what", "how", "logical_effect", "rule", "why"}


def show(repo, rev, path):
    p = subprocess.run(["git", "-C", str(repo), "show", f"{rev}:{path}"], capture_output=True, text=True, encoding="utf-8")
    return p.stdout if p.returncode == 0 else ""


def load(repo, rev, fs, f):
    return {r["id"]: r for r in map(json.loads, filter(None, show(repo, rev, f"catalog/{fs}/{f}").splitlines()))}


def strip_text(r):
    r = json.loads(json.dumps(r))
    for k in list(r):
        if k in TEXT:
            r.pop(k)
    b = r.get("build")
    for e in (b if isinstance(b, list) else [b] if isinstance(b, dict) else []):
        if isinstance(e, dict):
            e.pop("how", None)
    if isinstance(r.get("expected"), dict):
        r["expected"].pop("logical_effect", None)
    return r


def kind(a, b):
    if a is None:
        return "added"
    if b.get("status") == "retired" and a.get("status") != "retired":
        return "retired-" + str(b.get("retired_reason"))
    if strip_text(a) == strip_text(b):
        return "text"
    ch = sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k) and k not in TEXT)
    if "status" in ch:
        return "status"
    if "build" in ch:
        return "field-edit" if "field-edit" in json.dumps(b.get("build")) else "build"
    return "other:" + "+".join(ch[:3])


def sample(a):
    repo = Path(".").resolve()
    strata = defaultdict(list)
    for f in FILES:
        old, new = load(repo, a.base, a.fs, f), load(repo, a.head, a.fs, f)
        for i, b in new.items():
            if old.get(i) != b:
                strata[(f, kind(old.get(i), b))].append(i)
    ov = set(show(repo, a.base, f"catalog/{a.fs}/variation.tsv").splitlines())
    nv = show(repo, a.head, f"catalog/{a.fs}/variation.tsv").splitlines()
    strata[("variation.tsv", "variation")] = [l for l in nv[1:] if l not in ov]
    quota = dict((k, int(v)) for k, v in (x.split("=") for x in a.quota.split(",")))
    rng = random.Random(a.seed)
    cache = {}

    def rec(rev, f, i):
        if (rev, f) not in cache:
            cache[(rev, f)] = load(repo, rev, a.fs, f)
        return cache[(rev, f)].get(i)

    out, total = [], 0
    print("stratum\tchanged\tsampled")
    for (f, k), ids in sorted(strata.items()):
        if not ids:
            continue
        q = a.links if k.startswith("other:interacts_with") else quota.get(k, min(len(ids), a.small))
        pick = sorted(rng.sample(ids, min(q, len(ids))))
        total += len(ids)
        print(f"{f}:{k}\t{len(ids)}\t{len(pick)}")
        for i in pick:
            s = {"file": f, "kind": k, "stratum_size": len(ids)}
            if f == "variation.tsv":
                s["row"] = i
            else:
                s.update(id=i, before=rec(a.base, f, i), after=rec(a.head, f, i))
                mt = (s["after"] or {}).get("moved_to")
                if mt:
                    for g in FILES:
                        r = rec(a.head, g, mt)
                        if r:
                            s["moved_to_record"] = r
            out.append(s)
    dest = Path(a.out or f".corpus-work/{a.fs}/audit/sample-{a.head}.jsonl")
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text("".join(json.dumps(s, ensure_ascii=False) + "\n" for s in out), encoding="utf-8")
    print(f"{len(out)} sampled of {total} changes, seed {a.seed}: {dest}")


def rates(a):
    S = [json.loads(l) for l in open(a.sample, encoding="utf-8") if l.strip()]
    V = {v["n"]: v for v in (json.loads(l) for l in open(a.verdicts, encoding="utf-8") if l.strip())}
    if len(V) != len(S):
        print(f"{len(S)} sampled, {len(V)} verdicts", file=sys.stderr)
        sys.exit(1)
    agg = defaultdict(lambda: [0, 0, 0, 0])  # n, major, minor, size
    for n, s in enumerate(S, 1):
        k = (s["file"], s["kind"])
        g = agg[k]
        g[0] += 1
        g[3] = s["stratum_size"]
        v = V[n]
        if v["verdict"] == "error":
            g[1 if v.get("severity") == "major" else 2] += 1
    tot = sum(g[3] for g in agg.values())
    for label, pick in (("all errors", lambda g: g[1] + g[2]), ("major errors", lambda g: g[1])):
        p = var = 0.0
        for g in agg.values():
            w, r = g[3] / tot, pick(g) / g[0]
            p += w * r
            if g[0] > 1:
                var += w * w * r * (1 - r) / (g[0] - 1) * (1 - g[0] / g[3])
        h = 1.96 * math.sqrt(var)
        print(f"{label}: {p * 100:.1f}% (95% interval {max(0, p - h) * 100:.1f}-{(p + h) * 100:.1f}%) over {tot} changes")
    for (f, k), g in sorted(agg.items()):
        if g[1] or g[2]:
            print(f"  {f}:{k}: {g[1] + g[2]}/{g[0]} sampled wrong ({g[1]} major), {g[3]} changes")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fs", required=True)
    ap.add_argument("--base")
    ap.add_argument("--head", default="HEAD")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--out")
    ap.add_argument("--quota", default="text=25,field-edit=15,status=10,build=10,variation=15")
    ap.add_argument("--small", type=int, default=8)
    ap.add_argument("--links", type=int, default=4)
    ap.add_argument("--rates", action="store_true")
    ap.add_argument("--sample")
    ap.add_argument("--verdicts")
    a = ap.parse_args()
    if a.rates:
        if not (a.sample and a.verdicts):
            ap.error("--rates needs --sample and --verdicts")
        rates(a)
    else:
        if not a.base:
            ap.error("--base is required")
        sample(a)


if __name__ == "__main__":
    main()
