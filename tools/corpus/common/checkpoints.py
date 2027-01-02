#!/usr/bin/env python3
"""Choose the checkpoint releases of the version survey (corpus-version-survey step 3). Ported from the ext4 run (MAIN ff45e07).

Usage (from the repository root):
    python tools/corpus/common/checkpoints.py --change-points <folder with out.jsonl and releases.json> \
        --out .corpus-work/<fs>/checkpoints.json --fs <fs> [--long-term catalog/<fs>/long-term.json] [--src <corpus-src-root>]
        [--repo-root .]

Needs Python 3.9 or later. No git and no network: the release order, the cut-off and the latest release per release line come
from `releases.json`, written by change-points.py next to `out.jsonl` (with each tree's source-cache folder). No plug-in.

For each release line separately (the kernel and the tools are never compared) it takes the intervals of releases in which an
older form was written (`older_form.<line>.needs_release_in` of every change point) and chooses the smallest set of releases that
has one inside every interval: sort the intervals by their end and take each interval's last release, unless a release already
chosen falls inside it. The cut-off release is chosen first, since it is a checkpoint anyway, so every interval that starts at the
cut-off is covered by it. Among the choices, a long-term release replaces the interval's last release when one lies in the span
where the replacement still stabs every interval that choice was made for. A change point whose older form is still written by
the latest release has no closed interval and needs no release of its own.

Writes `--out`, a work file: the `releases` block (release, line, why it was chosen, the change points it covers, whether its tree
is in the source cache), plus `to_fetch`, the tags not in the cache (this script never fetches), and `open_only`, the change points
that need no checkpoint. Only `releases` is committed: it is merged into catalog/<fs>/sources.json as `survey.releases` (beside
`survey.cutoff`); the rest is for the run. Deterministic. Exits 1 on any input it cannot read.
"""
import argparse
import json
import os
import sys
from pathlib import Path


def fail(msg):
    print("checkpoints.py: " + msg, file=sys.stderr)
    sys.exit(1)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--change-points", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--fs", required=True)
    ap.add_argument("--repo-root", default=".")
    ap.add_argument("--long-term", help="long-term releases per line (default: catalog/<fs>/long-term.json; a missing default file means no preference)")
    ap.add_argument("--src")
    a = ap.parse_args()
    folder = Path(a.change_points)
    try:
        cps = [json.loads(l) for l in (folder / "out.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
        rel = json.loads((folder / "releases.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        fail("cannot read the change points: %s" % e)
    lt_path = Path(a.long_term) if a.long_term else Path(a.repo_root) / "catalog" / a.fs / "long-term.json"
    if a.long_term and not lt_path.is_file():
        fail("cannot read %s" % lt_path)
    lt = json.loads(lt_path.read_text(encoding="utf-8")) if lt_path.is_file() else {}
    root = Path(a.src or os.environ.get("CORPUS_SRC") or Path.home() / ".cache" / "corpus-src")

    releases, to_fetch, open_only = [], [], []
    for line, info in sorted(rel.items()):
        order = info["releases"]
        idx = {t: i for i, t in enumerate(order)}
        longterm = {t for t in lt.get(line, []) if t in idx}
        reqs = []
        for cp in cps:
            of = cp["older_form"].get(line)
            if not of:
                continue
            for iv in of["needs_release_in"]:
                reqs.append((idx[iv["to"]], idx[iv["from"]], cp["id"]))
        reqs.sort()
        chosen = {idx[info["cutoff"]]: {"why": ["cutoff"], "assigned": []}}
        for end, start, cid in reqs:
            if any(start <= c <= end for c in chosen):
                continue
            chosen[end] = {"why": ["last release of the range of a change point"], "assigned": [(start, end, cid)]}
        # Assign later intervals to the choice that first stabs them, then try to move each choice onto a long-term release.
        points = sorted(chosen)
        for end, start, cid in reqs:
            hit = [c for c in points if start <= c <= end]
            if hit and hit[0] in chosen and chosen[hit[0]]["assigned"] and (start, end, cid) not in chosen[hit[0]]["assigned"]:
                chosen[hit[0]]["assigned"].append((start, end, cid))
        final = {}
        for g in points:
            info_g = chosen[g]
            pick, why = g, info_g["why"]
            if info_g["assigned"] and g != idx[info["cutoff"]]:
                lo = max(s for s, e, c in info_g["assigned"])
                cand = [i for i in range(lo, g + 1) if order[i] in longterm]
                if cand:
                    pick, why = max(cand), ["long-term release inside the ranges it serves"]
                    if pick == g:
                        why = ["last release of the range, and a long-term release"]
            final[pick] = why
        # Every interval must be stabbed; fail loudly otherwise.
        for end, start, cid in reqs:
            if not any(start <= c <= end for c in final):
                fail("%s: change point %s has no checkpoint inside %s..%s" % (line, cid, order[start], order[end]))
        for pick in sorted(final):
            tag = order[pick]
            covers = []
            for cp in cps:
                of = cp["older_form"].get(line)
                if of and any(idx[iv["from"]] <= pick <= idx[iv["to"]] for iv in of["needs_release_in"]):
                    covers.append(cp["id"])
            cached = (root / info.get("cache", line) / tag).is_dir()
            if not cached:
                to_fetch.append({"source": line, "tag": tag})
            releases.append({"source": line, "release": tag, "why": final[pick], "long_term": tag in longterm,
                             "cutoff": tag == info["cutoff"], "covers": covers, "in_source_cache": cached})
    for cp in cps:
        if not any(of["needs_release_in"] for of in cp["older_form"].values()):
            open_only.append(cp["id"])
    res = {"releases": releases, "to_fetch": to_fetch, "open_only": open_only,
           "lines": {k: {"cutoff": v["cutoff"], "latest": v["latest"]} for k, v in sorted(rel.items())}}
    tmp = Path(str(a.out) + ".tmp")
    tmp.write_text(json.dumps(res, indent=1) + "\n", encoding="utf-8", newline="\n")
    os.replace(tmp, a.out)
    print("checkpoints: %s" % ", ".join("%s %d" % (k, sum(1 for r in releases if r["source"] == k)) for k in sorted(rel)))
    print("change points with no closed range (latest writes the older form): %d" % len(open_only))


if __name__ == "__main__":
    main()
