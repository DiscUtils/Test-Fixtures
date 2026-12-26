#!/usr/bin/env python3
"""The checklist: one row per form of the frozen catalog, with its case rule, its home fixture and three status marks, derived by
script and filled from the fixtures' tallies, their build logs and the test results. Also the coverage report.

Usage:
    checklist.py build  --fs FS                     write catalog/<fs>/checklist.tsv
    checklist.py report --fs FS [--out FILE]        write the coverage report (default catalog/<fs>/coverage.md)

Inputs: catalog/<fs>/cases.jsonl and invariants.jsonl (frozen; read only), catalog/<fs>/case-rules.tsv (id, rule, note),
images/<fs>/*.tally.json (tally.py fixture: the cases each fixture holds, count 1 or more), images/<fs>/*.build.json (the cases each
build log introduces: `cases_introduced`), and test results in catalog/<fs>/results/*.tsv (columns: id, mark `reads` or `writes`,
result `ok` or `fail`, fixture) when there are any.

Columns of checklist.tsv: id, kind (case, invariant), area, form (the scenario or rule), pointer (the first source pointer),
rule, origin (writer, old, foreign, field-edit, broken), scope (object, volume), home (the fixtures whose build aims at the case,
`;`-separated, or -), contained (fixture slugs, `;`-separated), contained_by (tally, proven, claimed, or -), first_path (where the
first fixture holds it), reads, writes (ok, fail or -).

- contained_by `tally`: the rule holds on a fixture's image; `proven`: a per-case trigger and proof proved it in a fixture (status
  proven; cases.jsonl `expected.observed.fixture`), counted only while that fixture's manifest exists; `claimed`: only a build log introduces it (no rule holds).
Prints one line. Exit 0, or 2 when it could not run. Python 3.9+, standard library only.
"""
import argparse
import collections
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = next((p for p in HERE.parents if (p / "catalog").is_dir() and (p / "tools").is_dir()), HERE.parents[2])
sys.path.insert(0, str(HERE))
import gitrel  # noqa: E402
import tally as tl  # noqa: E402
import fixturelib as fl  # noqa: E402

COLUMNS = ["id", "kind", "area", "form", "pointer", "rule", "origin", "scope", "home", "contained", "contained_by", "first_path",
           "reads", "writes"]
CORE_WRITERS = ()   # from the fs plug-in (CORE_WRITERS: writer names that make a case origin `writer`; others are `foreign`)
VOLUME_KINDS = ()   # from the fs plug-in (VOLUME_KINDS: applies_to kinds that make a rule volume-scoped)


def load_plugin_names(fs):
    global CORE_WRITERS, VOLUME_KINDS
    p = gitrel.load_plugin(fs)
    missing = [n for n in ("CORE_WRITERS", "VOLUME_KINDS") if not getattr(p, n, None)]
    if missing:
        sys.exit(f"checklist.py: .claude/skills/corpus-{fs}/scripts/plugin.py must define {' and '.join(missing)} "
                 f"(conventions section 1, the plug-in contract)")
    CORE_WRITERS = tuple(p.CORE_WRITERS)
    VOLUME_KINDS = tuple(p.VOLUME_KINDS)


def jsonl(p):
    return [json.loads(x) for x in Path(p).read_text(encoding="utf-8").splitlines() if x.strip()] if Path(p).is_file() else []


def clean(s, n=160):
    s = " ".join(str(s or "").replace("\t", " ").split())
    return s if len(s) <= n else s[:n - 3] + "..."


def origin(rec, kind):
    if kind == "invariant":
        return "broken"
    b = rec.get("build") or [{}]
    b = b if isinstance(b, dict) else b[0] if isinstance(b[0], dict) else {}
    if b.get("by") == "field-edit":
        return "field-edit"
    if str(b.get("era", "latest")).startswith("older"):
        return "old"
    w = str(b.get("writer", "")).lower()
    if w and not any(x in w for x in CORE_WRITERS):
        return "foreign"
    return "writer"


def scope(rec, key, prefixes):
    if key and key != "-":
        try:
            atoms = [a for alt in tl.parse(key) for a in alt]
            return "object" if any(not a[1].startswith(prefixes) for a in atoms) else "volume"
        except ValueError:
            pass
    kinds = rec.get("applies_to") or rec.get("applies_to_cases") or []
    if kinds and all(any(v in str(k).lower() for v in VOLUME_KINDS) for k in kinds):
        return "volume"
    return "object" if kinds else "volume"


def rows(fs):
    cat = REPO / "catalog" / fs
    load_plugin_names(fs)
    keys = tl.load_rules(fs)
    prefixes = tl.plugin(fs).VOLUME_PREFIXES
    folder = REPO / "images" / fs
    tallied = collections.defaultdict(list)    # id -> [(slug, path)]
    claimed = collections.defaultdict(list)    # id -> the fixtures whose build log introduces it: its home
    for t in sorted(folder.glob("*.tally.json")):
        d = json.loads(t.read_text(encoding="utf-8"))
        cases = d.get("cases") or {}
        for cid in sorted(tl.held(cases)):
            e = cases[cid]
            tallied[cid].append((d["fixture"], f"{e['file']}:{e['at']}" if e.get("file") else e["at"]))
    for b in sorted(folder.glob("*.build.json")):
        d = json.loads(b.read_text(encoding="utf-8"))
        for cid in fl.aimed_cases(d):
            claimed[cid].append(d.get("fixture", b.name[:-len(".build.json")]))
    results = collections.defaultdict(dict)
    for r in sorted((cat / "results").glob("*.tsv")) if (cat / "results").is_dir() else []:
        for n, line in enumerate(r.read_text(encoding="utf-8").splitlines()):
            parts = line.split("\t")
            if n == 0 or len(parts) < 3:
                continue
            prev = results[parts[0]].get(parts[1])
            results[parts[0]][parts[1]] = "fail" if "fail" in (prev, parts[2]) else parts[2]
    out = []
    for kind, recs in (("case", jsonl(cat / "cases.jsonl")), ("invariant", jsonl(cat / "invariants.jsonl"))):
        for rec in recs:
            if rec.get("status") == "retired":
                continue
            cid = rec["id"]
            key = keys.get(cid, ("", ""))[0] or ""
            obs = (rec.get("expected") or {}).get("observed") or {}
            proven = obs.get("fixture") if rec.get("status") == "proven" else None
            if proven and not (folder / f"{proven}.manifest.json").is_file():
                proven = None   # the proof's fixture is gone (wiped or never rebuilt): it no longer contains the case
            slugs, by, first = [], "-", "-"
            if tallied.get(cid):
                slugs, by, first = [s for s, _ in tallied[cid]], "tally", tallied[cid][0][1]
            if proven:
                if proven not in slugs:
                    slugs.append(proven)
                by = by if by != "-" else "proven"
            if not slugs and claimed.get(cid):
                slugs, by = claimed[cid], "claimed"
            pointers = rec.get("pointers") or []
            out.append({"id": cid, "kind": kind, "area": rec.get("area", ""),
                        "form": clean(rec.get("scenario") or rec.get("rule")), "pointer": clean(pointers[0] if pointers else "", 80),
                        "rule": key or "?", "origin": origin(rec, kind), "scope": scope(rec, key, prefixes),
                        "home": ";".join(sorted(set(claimed.get(cid, [])))) or "-",
                        "contained": ";".join(sorted(set(slugs))) or "-", "contained_by": by, "first_path": clean(first, 120),
                        "reads": results[cid].get("reads", "-"), "writes": results[cid].get("writes", "-")})
    return out


def write_checklist(fs):
    rs = rows(fs)
    p = REPO / "catalog" / fs / "checklist.tsv"
    p.write_text("\t".join(COLUMNS) + "\n" + "".join("\t".join(r[c] for c in COLUMNS) + "\n" for r in rs), encoding="utf-8",
                 newline="\n")
    c = collections.Counter(r["contained_by"] for r in rs)
    return f"checklist {fs}: {len(rs)} forms, {len(rs) - c['-']} contained (tally {c['tally']}, proven {c['proven']}, " \
           f"claimed {c['claimed']}) -> {p.relative_to(REPO).as_posix()}"


def report(fs, out):
    rs = rows(fs)
    def pct(a, b):
        return f"{100 * a / b:.0f}%" if b else "-"
    lines = [f"# {fs} coverage report", "",
             "Forms contained in a fixture against forms listed (catalog/" + fs + "/checklist.tsv, made by "
             "tools/corpus/common/checklist.py). `tally`: a fixture's image satisfies the form's case rule "
             "(catalog/" + fs + "/case-rules.tsv); `proven`: a per-case trigger and proof proved it in a fixture; `claimed`: only "
             "a build log introduces it.", ""]
    contained = [r for r in rs if r["contained_by"] != "-"]
    lines += [f"**Total: {len(contained)} of {len(rs)} forms contained ({pct(len(contained), len(rs))}).**", ""]
    for title, field in (("By kind", "kind"), ("By origin", "origin"), ("By scope", "scope"), ("By area", "area")):
        lines += [f"## {title}", "", "| | listed | contained | tally | proven | claimed | with a rule | not tallied (`-`) |",
                  "|---|---:|---:|---:|---:|---:|---:|---:|"]
        groups = collections.defaultdict(list)
        for r in rs:
            groups[r[field]].append(r)
        for g in sorted(groups):
            x = groups[g]
            c = collections.Counter(r["contained_by"] for r in x)
            keyed = sum(1 for r in x if r["rule"] not in ("-", "?"))
            lines.append(f"| {g} | {len(x)} | {len(x) - c['-']} ({pct(len(x) - c['-'], len(x))}) | {c['tally']} | {c['proven']} | "
                         f"{c['claimed']} | {keyed} | {sum(1 for r in x if r['rule'] == '-')} |")
        lines.append("")
    per_fixture = collections.Counter(s for r in contained for s in r["contained"].split(";"))
    lines += ["## Forms per fixture", "", "| fixture | forms |", "|---|---:|"]
    lines += [f"| {s} | {n} |" for s, n in sorted(per_fixture.items(), key=lambda kv: (-kv[1], kv[0]))]
    lines += ["", "## Uncovered forms with a case rule (the next gap fixtures)", "",
              "Writer-produced first; each line: id, origin, scope, rule, form.", ""]
    order = {"writer": 0, "old": 1, "foreign": 2, "field-edit": 3, "broken": 4}
    gaps = sorted((r for r in rs if r["contained_by"] == "-" and r["rule"] not in ("-", "?")),
                  key=lambda r: (order.get(r["origin"], 9), r["id"]))
    lines += [f"- {r['id']} ({r['origin']}, {r['scope']}) `{r['rule']}`: {r['form']}" for r in gaps]
    untallied = [r for r in rs if r["contained_by"] == "-" and r["rule"] in ("-", "?")]
    lines += ["", f"## Uncovered forms without a case rule ({len(untallied)})", "",
              "These need a fixture built for them whose log introduces them (or a richer tally).", ""]
    lines += [f"- {r['id']} ({r['origin']}): {r['form']}" for r in sorted(untallied, key=lambda r: r["id"])]
    p = Path(out) if out else REPO / "catalog" / fs / "coverage.md"
    p.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    return f"coverage {fs}: {len(contained)}/{len(rs)} forms contained, {len(gaps)} gaps with a rule -> {p.as_posix()}"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["build", "report"])
    ap.add_argument("--fs", required=True)
    ap.add_argument("--out")
    a = ap.parse_args()
    try:
        print(write_checklist(a.fs) if a.cmd == "build" else report(a.fs, a.out))
        return 0
    except (OSError, ValueError, KeyError, tl.Fatal) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
