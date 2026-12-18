#!/usr/bin/env python3
"""Collect the change points of a format for the version survey (corpus-version-survey step 2). It does not check claims (recall
over proof: check-citations.py checks that pointers exist, Phase 2 builds and observes).

Usage, from the repository root:
    python tools/corpus/common/change-points.py --fs <fs> --out <folder>
           [--keys catalog/<fs>/change-keys.json] [--candidates .corpus-work/<fs>/ledger-candidates.jsonl ...] [--repo-root .] [--src-root "${CORPUS_SRC:-...}"]
    python tools/corpus/common/change-points.py --fs <fs> --list-candidates [--candidates ...]

Needs TREES in .claude/skills/corpus-<fs>/scripts/plugin.py (release-tag regex and prefix per git tree; formats without release tags use format
versions and do not run this script) and git. Release lists come from one `git for-each-ref` per tree (gitrel.Git); the cut-off per
tree from catalog/<fs>/sources.json (`survey.cutoff.<tree>`) or the plug-in; the latest release is the pinned tag of the tree's source in
sources.json. A release is written `<prefix><tag>` (the primary tree has no prefix), or `<= <prefix><cut-off>`.

Inputs: catalog/<fs>/cases.jsonl, the candidate files (lines {"case", "what", "pointers"}; a candidate is named by a hash of case and
what, which --list-candidates prints with `M` when it carries a change marker), and the keys file, the decision record (a missing
default `catalog/<fs>/change-keys.json` means no decisions yet and is treated as empty; a missing file given with --keys is an error):
  {"change_points": [{"id", "change_key", "kind", "what", "past_cases": [...], "current_cases": [...], "other_cases": [...],
                      "candidates": [hash, ...], "at": [release, ...], "older_form": [{"from": release, "to": release or null,
                      "writer"}], "areas": [...], "area_reason", "notes"}],
   "not_change_points": [{"candidates": [...], "reason"}], "rejected": [{"candidates": [...], "reason"}]}
A past-form case is one with `superseded_by` or a `build.era` starting `older:`; its era's release (`older:<writer> <release>`) gives
a one-release range, `older_form` in the keys file gives wider ones (`to` null: the latest still writes it).
It fails, listing every problem, on: a past-form case in no change point or in two; a listed past case that is not a past form; an
unknown case or candidate; a candidate classified twice; an unclassified candidate with a change marker; cases of several features
without `areas` and `area_reason`; a change point without any release range; a release that is not a release of its tree between
cut-off and latest.
Writes to --out: out.jsonl (one change point per line, with `older_form.<tree>.needs_release_in`, read by checkpoints.py),
not-change-points.tsv, rejected.tsv and releases.json (release order, cut-off, latest and cache folder per tree). Exit 1 on any
problem, 2 on bad input.
"""
import argparse
import hashlib
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gitrel as G  # noqa: E402

MARKER = re.compile(r"\b(before|until|through|replaced?|replaces|instead|changed?|no longer|removed|widened|lowered|earlier|"
                    r"previously|past form|used to|stopped|became|fixed|up to|older|only since|only from|rather than|was|were|"
                    r"differs?)\b", re.I)


def cand_hash(case, what):
    return hashlib.sha1(f"{case}\x00{what}".encode("utf-8")).hexdigest()[:8]


def load_candidates(files):
    out, seen = [], set()
    for f in files:
        for n, rec in enumerate(G.read_jsonl(f), 1):
            if not isinstance(rec, dict) or "case" not in rec or "what" not in rec:
                raise G.Fail(f"{f}: line {n}: a candidate needs case and what")
            h = cand_hash(rec["case"], rec["what"])
            if h not in seen:
                seen.add(h)
                out.append(dict(rec, hash=h))
    return out


class Lines:
    """Release lines of the plug-in's trees: order, cut-off, latest, release-string parsing."""

    def __init__(self, fs, catalog, src_root):
        plugin = G.load_plugin(fs)
        trees = G.need_trees(plugin, fs, "change-points.py")
        self.git = G.Git(plugin, catalog, src_root)
        pinned = {G.cache_name(s): s.get("tag") for s in G.read_sources(catalog) if s.get("kind") == "git"}
        self.lines = {}
        for t, conf in trees.items():
            latest = pinned.get(conf.get("cache", t))
            if not latest:
                raise G.Fail(f"tree {t}: no git source in sources.json")
            rel = self.git.releases(t)
            cut = self.git.cutoff(t)
            for tag in (cut, latest):
                if tag not in rel:
                    raise G.Fail(f"tree {t}: {tag} is not a release tag (regex {conf['re']})")
            rel = rel[rel.index(cut):rel.index(latest) + 1]
            self.lines[t] = dict(prefix=conf.get("prefix", ""), cutoff=cut, latest=latest, releases=rel,
                                 index={r: i for i, r in enumerate(rel)}, cache=conf.get("cache", t))

    def parse(self, spec):
        """'<= v2.6.28', 'e2fsprogs v1.42', 'v3.8' -> (tree, tag)"""
        s = spec.strip()
        le = s.startswith("<=")
        s = s[2:].strip() if le else s
        tree = next((t for t, c in self.lines.items() if c["prefix"] and s.startswith(c["prefix"])), None) or \
            next(t for t, c in self.lines.items() if not c["prefix"])
        tag = s[len(self.lines[tree]["prefix"]):].strip()
        line = self.lines[tree]
        if le and G.vkey(tag) <= G.vkey(line["cutoff"]):
            return tree, line["cutoff"]
        if tag in line["index"]:
            return tree, tag
        if G.vkey(tag) < G.vkey(line["cutoff"]):
            return tree, line["cutoff"]
        raise ValueError(f"{spec!r} is not a release of {tree} between {line['cutoff']} and {line['latest']}")

    def era_release(self, era):
        """the release at the end of `older:<writer> <release>`, or None"""
        words = era[len("older:"):].split()
        for n in (2, 1):
            if len(words) > n:
                try:
                    return self.parse(" ".join(words[-n:]))
                except ValueError:
                    pass
        return None


def as_list(v):
    return v if isinstance(v, list) else [] if v is None else [v]


def is_past(case):
    return bool(case.get("superseded_by")) or any(str(b.get("era", "")).startswith("older:")
                                                  for b in as_list(case.get("build")) if isinstance(b, dict))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--fs", required=True)
    ap.add_argument("--keys", help="the keys file (default: catalog/<fs>/change-keys.json under --repo-root)")
    ap.add_argument("--out")
    ap.add_argument("--candidates", nargs="*")
    ap.add_argument("--repo-root", default=".")
    ap.add_argument("--src-root")
    ap.add_argument("--list-candidates", action="store_true")
    a = ap.parse_args()
    catalog = Path(a.repo_root) / "catalog" / a.fs
    cfiles = a.candidates if a.candidates is not None else \
        [p for p in [G.work_dir(catalog) / "ledger-candidates.jsonl"] if p.is_file()]
    cands = load_candidates(cfiles)
    if a.list_candidates:
        for c in cands:
            print(f"{c['hash']}\t{'M' if MARKER.search(c['what']) else '-'}\t{c['case']}\t{c['what']}")
        return 0
    if not a.out:
        raise G.Fail("--out is required")
    default_keys = not a.keys
    if default_keys:
        a.keys = str(catalog / "change-keys.json")
    cases = {r["id"]: r for r in G.read_jsonl(catalog / "cases.jsonl")}
    if default_keys and not Path(a.keys).is_file():
        print(f"change-points.py: no {a.keys}: no decisions yet, treated as empty", file=sys.stderr)
        keys = {}
    elif not Path(a.keys).is_file():
        raise G.Fail(f"keys file not found: {a.keys}")
    else:
        keys = json.loads(Path(a.keys).read_text(encoding="utf-8"))
    lines = Lines(a.fs, catalog, a.src_root)
    by_hash = {c["hash"]: c for c in cands}
    err, owner, past_in = [], {}, {}
    for grp_name in ("change_points", "not_change_points", "rejected"):
        for g in keys.get(grp_name, []):
            for h in g.get("candidates", []):
                if h not in by_hash:
                    err.append(f"{g.get('id', grp_name)}: candidate {h} is in no candidate file")
                elif h in owner:
                    err.append(f"candidate {h} is classified twice ({owner[h]}, {g.get('id', grp_name)})")
                else:
                    owner[h] = g.get("id", grp_name)
    seen_ids = set()
    for cp in keys.get("change_points", []):
        miss = [k for k in ("id", "change_key", "kind", "what", "past_cases") if k not in cp]
        if miss:
            err.append(f"change point {cp.get('id')}: missing {', '.join(miss)}")
            continue
        if cp["id"] in seen_ids or cp["change_key"] in seen_ids:
            err.append(f"duplicate change point id or key: {cp['id']} / {cp['change_key']}")
        seen_ids |= {cp["id"], cp["change_key"]}
        for cid in cp["past_cases"] + cp.get("current_cases", []) + cp.get("other_cases", []):
            if cid not in cases:
                err.append(f"{cp['id']}: case {cid} is not in cases.jsonl")
        for cid in cp["past_cases"]:
            if cid in past_in:
                err.append(f"past-form case {cid} is in {past_in[cid]} and {cp['id']}")
            past_in[cid] = cp["id"]
            if cid in cases and not is_past(cases[cid]):
                err.append(f"{cp['id']}: {cid} is listed as a past form but has no superseded_by and no older: era")
    for cid, c in sorted(cases.items()):
        if is_past(c) and c.get("status") != "retired" and cid not in past_in:
            err.append(f"past-form case {cid} is in no change point")
    for c in cands:
        if c["hash"] not in owner and MARKER.search(c["what"]):
            err.append(f"candidate {c['hash']} ({c['case']}) carries a change marker and is not classified: {c['what'][:100]}")
    records = []
    for cp in keys.get("change_points", []):
        if "past_cases" not in cp:
            continue
        cs = cp["past_cases"] + cp.get("current_cases", []) + cp.get("other_cases", [])
        feats = sorted({cases[c].get("feature") for c in cs if c in cases})
        if len(feats) > 1 and not (set(feats) <= set(cp.get("areas", [])) and cp.get("area_reason")):
            err.append(f"{cp['id']}: cases of several features {feats} without areas and area_reason")
        ranges = {}
        try:
            for cid in cp["past_cases"]:
                c = cases.get(cid, {})
                if c.get("status") == "retired":
                    continue
                for b in as_list(c.get("build")):
                    if isinstance(b, dict) and str(b.get("era", "")).startswith("older:"):
                        got = lines.era_release(b["era"])
                        if got:
                            ranges.setdefault(got[0], []).append((got[1], got[1], b.get("writer", ""), cid))
            for r in cp.get("older_form", []):
                t, frm = lines.parse(r["from"])
                to = lines.parse(r["to"])[1] if r.get("to") else None
                ranges.setdefault(t, []).append((frm, to, r.get("writer", "keys file"), r.get("case")))
            at = {}
            for spec in cp.get("at", []):
                t, tag = lines.parse(spec)
                at.setdefault(t, []).append(tag)
        except ValueError as e:
            err.append(f"{cp['id']}: {e}")
            continue
        if not ranges:
            err.append(f"{cp['id']}: no release range: no past case names an older: release; give older_form in the keys file")
            continue
        older, disc = {}, []
        for t, rs in sorted(ranges.items()):
            idx, rel = lines.lines[t]["index"], lines.lines[t]["releases"]
            closed = sorted({(idx[f], idx[to]) for f, to, _, _ in rs if to}, key=lambda x: (x[1], x[0]))
            older[t] = {"latest_still_writes": any(to is None for _, to, _, _ in rs),
                        "needs_release_in": [{"from": rel[x], "to": rel[y], "writers": sorted({w for f, to, w, _ in rs
                                              if to and idx[f] == x and idx[to] == y})} for x, y in closed],
                        "all_writers": sorted({f"{w}: {f}..{to or 'latest'}" for f, to, w, _ in rs})}
            for iv in older[t]["needs_release_in"]:
                nxt = idx[iv["to"]] + 1
                after = rel[nxt] if nxt < len(rel) else None
                if t in at and after not in at[t]:
                    disc.append(f"{t}: older form written up to {iv['to']}, next release {after}, change point says {at[t]}")
        records.append({"id": cp["id"], "change_key": cp["change_key"], "kind": cp["kind"], "what": cp["what"], "areas": feats,
                        "at": at, "older_form": older,
                        "cases": {"past": [c for c in cp["past_cases"] if cases.get(c, {}).get("status") != "retired"],
                                  "past_retired": [c for c in cp["past_cases"] if cases.get(c, {}).get("status") == "retired"],
                                  "current": cp.get("current_cases", []), "other": cp.get("other_cases", [])},
                        "candidates": [{k: by_hash[h].get(k) for k in ("hash", "case", "what", "pointers")} for h in cp.get("candidates", [])
                                       if h in by_hash],
                        "discrepancies": disc + cp.get("discrepancies", []), "notes": cp.get("notes", "")})
    if err:
        for e in err:
            print(f"change-points.py: {e}", file=sys.stderr)
        return 1
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    tsv = lambda rows: "candidate\tcase\treason\tclaim\n" + "".join("\t".join(str(x).replace("\t", " ").replace("\n", " ")
                                                                               for x in r) + "\n" for r in sorted(rows))
    groups = {n: [(h, by_hash[h]["case"], g.get("reason", ""), by_hash[h]["what"]) for g in keys.get(n, [])
                  for h in g.get("candidates", [])] for n in ("not_change_points", "rejected")}
    groups["not_change_points"] += [(c["hash"], c["case"], "introduction or description only (no change marker)", c["what"])
                                    for c in cands if c["hash"] not in owner]
    files = {"out.jsonl": "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in sorted(records, key=lambda r: r["id"])),
             "not-change-points.tsv": tsv(groups["not_change_points"]), "rejected.tsv": tsv(groups["rejected"]),
             "releases.json": json.dumps({t: {k: c[k] for k in ("cutoff", "latest", "releases", "cache")}
                                          for t, c in sorted(lines.lines.items())}, indent=1) + "\n"}
    for name, text in files.items():
        tmp = out / (name + ".tmp")
        tmp.write_text(text, encoding="utf-8", newline="\n")
        os.replace(tmp, out / name)
    lines.git.close()
    print(f"change points: {len(records)}; candidates: {len(cands)} ({len(owner)} classified)", file=sys.stderr)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except G.Fail as e:
        print(f"error: {e}", file=sys.stderr)
        sys.exit(2)
