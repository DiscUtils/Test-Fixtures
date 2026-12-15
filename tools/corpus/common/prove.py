#!/usr/bin/env python3
"""Turn a fixture's observation into record updates (corpus-build section 5): run compare, and write a merge unit with the records
of the cases the fixture proves.

Usage:
    python tools/corpus/common/prove.py --manifest images/<fs>/<slug>.manifest.json
           --observation .corpus-work/<fs>/observe/<slug>.observation.json --catalog catalog/<fs> --unit .corpus-work/<fs>/build/<slug>
           [--build images/<fs>/<slug>.build.json] [--root .] [--observation-wins ID,...]

compare.py runs first (its rules, fixture.md section 7). A fixture problem (an image changed, a disagreement, ...) proves nothing:
no out.jsonl is written. Otherwise each case that passes, and each case whose expectation was `unobserved` and is now observed,
becomes its record with (record-format section 2, "Phase 2 fields"):
  status "proven", confidence "observed";
  trigger, proof     catalog/<fs>/triggers/<ID>.sh and proofs/<ID>.sh, which must exist under --root;
  producible_by      from the default route (the first of `build`) and the build record's `driver` dependency: a field edit is
                     `none`; an `older:` era is `older-driver: <driver version>`; a writer named "... driver" is `latest-driver`;
                     another writer is `latest-tools-option` with route options, else `format-tools-only`;
  expected.observed  {"reader", "checker", "fixture", "driver", "tools", "at"}: the observed words (the `isolated` ones when the
                     observation holds them), the slug, the driver of the manifest's loaded view, the observation's tools other than
                     the observe script, and the observation's time.
In a packed fixture an `unobserved` expectation is filled only from `isolated` words: a fixture-wide word cannot be laid on one case.
--observation-wins ID,... (corpus-build section 5, "The observation differs from the expectation"): a named case whose only
failures are reader-word / checker-word (an own fixture, or `isolated` words) is proven with the observed words in
expected.observed, and `notes` gets one line naming each word that changed. A named case that fails on anything else is not
proven (observation-wins-refused); one that did not fail on a word is handled as usual and named in log.md.
The unit gets out.jsonl, log.md (with its `RECORDS <n>` line for merge.py) and failing.txt (`<ID> [code] message` per case not
proven: compare's failures, a missing trigger or proof, an unobserved case of a packed fixture). Refused when the unit has a MERGED
file. Then: merge.py --fs <fs> --into catalog/<fs>/cases.jsonl <unit> (and invariants.jsonl for invariants).

Output: one line `prove <slug>: P proven, F not proven; <unit>`. Exit 0 when every case is proven, 1 when some are not, 2 when it
could not run. Python 3.9+, standard library only.
"""
import argparse
import copy
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import compare as cmp  # noqa: E402


def default_route(rec):
    b = rec.get("build")
    if isinstance(b, list):
        b = b[0] if b else None
    return b if isinstance(b, dict) else {}


def producible_by(rec, driver_version):
    route = default_route(rec)
    if route.get("by") == "field-edit" or "break" in rec:
        return "none"
    if str(route.get("era") or "latest").startswith("older"):
        return f"older-driver: {driver_version or route.get('era')}"
    if "driver" in str(route.get("writer") or "").lower():
        return "latest-driver"
    return "latest-tools-option" if route.get("options") else "format-tools-only"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--observation", required=True)
    ap.add_argument("--catalog", required=True)
    ap.add_argument("--unit", required=True)
    ap.add_argument("--build")
    ap.add_argument("--root", default=".")
    ap.add_argument("--observation-wins", default="", metavar="ID,...",
                    help="cases whose observed words replace a differing expectation (corpus-build section 5)")
    a = ap.parse_args()
    wins = {x for x in a.observation_wins.split(",") if x}
    unit = Path(a.unit)
    try:
        if (unit / "MERGED").exists():
            raise cmp.Fatal(f"{unit} is already merged; give a new unit folder")
        r = cmp.compare(a.manifest, a.observation, a.catalog)
        manifest, obs = r["manifest"], r["observation"]
        fs = manifest.get("catalog")
        build_path = Path(a.build) if a.build else Path(a.manifest).resolve().parent / f"{r['slug']}.build.json"
        build = cmp.load_json(build_path) if build_path.is_file() else {}
    except cmp.Fatal as e:
        print(f"error: {e}", file=sys.stderr)
        return 2

    deps = build.get("dependencies") if isinstance(build, dict) and isinstance(build.get("dependencies"), list) else []
    driver = next((d for d in deps if isinstance(d, dict) and d.get("role") == "driver"), {})
    views = [v for v in manifest.get("views", []) if isinstance(v, dict)]
    loaded = next((v for v in views if v.get("reading") == "loaded"), views[0] if views else {})
    where = obs.get("where") if isinstance(obs.get("where"), dict) else {}
    # the loaded view's driver names a dependency of the manifest, which gives its version
    named = next((d for d in manifest.get("dependencies") or [] if isinstance(d, dict) and d.get("name") == loaded.get("driver")), {})
    reader = (f"{named['name']} {named['version']}" if named.get("version") else loaded.get("driver")) or where.get("driver")
    tools = where.get("tools") if isinstance(where.get("tools"), dict) else {}
    tools_text = ", ".join(f"{k} {v}" for k, v in sorted(tools.items()) if k != "observe")
    packed = len(r["cases"]) > 1
    obs_cases = obs.get("cases") if isinstance(obs.get("cases"), dict) else {}

    failing = [(c, code, m) for c, code, m in r["lines"] if c != "-" and r["results"].get(c) == "fail"]
    proven = []
    won, unused = {}, []  # won: case -> the words that differed, {role: (expected, observed)}
    for cid in sorted(wins):
        codes = {code for c, code, _ in failing if c == cid}
        if r["results"].get(cid) != "fail" or not codes:
            unused.append(cid)
        elif codes <= {"reader-word", "checker-word"}:
            o = obs_cases.get(cid) or {}
            words = o["isolated"] if isinstance(o.get("isolated"), dict) else o
            won[cid] = {role: ("/".join(sorted(cmp.expectation(r["records"][cid], role))), words.get(role))
                        for role in ("reader", "checker") if f"{role}-word" in codes}
            failing = [x for x in failing if x[0] != cid]
            r["results"][cid] = "pass"
        else:
            failing.append((cid, "observation-wins-refused", f"it fails on more than a word ({', '.join(sorted(codes))}); "
                                                             f"a packed fixture's word needs `isolated` words first"))
    if r["fixture_problems"]:
        failing += [("-", code, m) for c, code, m in r["lines"] if c == "-" and code != "dump-self-inconsistent"]
    else:
        for cid, result in sorted(r["results"].items()):
            if result == "fail":
                continue
            o = obs_cases[cid]
            words = o["isolated"] if isinstance(o.get("isolated"), dict) else o
            if result == "unobserved" and packed and not isinstance(o.get("isolated"), dict):
                failing.append((cid, "needs-isolation", "the expectation is unobserved and the fixture is packed: observe the case "
                                                        "on an isolated scratch fixture and put its words in `isolated`"))
                continue
            paths = {k: f"catalog/{fs}/{k}s/{cid}.sh" for k in ("trigger", "proof")}
            missing = [p for p in paths.values() if not (Path(a.root) / p).is_file()]
            if missing:
                failing.append((cid, "script-missing", ", ".join(missing) + " not found"))
                continue
            rec = copy.deepcopy(r["records"][cid])
            rec["status"] = "proven"
            rec["confidence"] = "observed"
            rec.update(paths)
            rec["producible_by"] = producible_by(rec, driver.get("version"))
            exp = rec.get("expected") if isinstance(rec.get("expected"), dict) else {}
            observed = {role: words[role] for role in ("reader", "checker") if isinstance(words.get(role), str)}
            observed.update(fixture=r["slug"], driver=reader, tools=tools_text, at=obs.get("timestamp"))
            exp["observed"] = {k: v for k, v in observed.items() if v}
            rec["expected"] = exp
            if cid in won:
                said = "; ".join(f"{role} {o} where Phase 1 expected {e}" for role, (e, o) in sorted(won[cid].items()))
                line = f"Phase 2 ({r['slug']}, {obs.get('timestamp')}): observed {said}; the observation wins (corpus-build section 5)."
                rec["notes"] = (rec.get("notes") + "\n" if rec.get("notes") else "") + line
            proven.append(rec)

    unit.mkdir(parents=True, exist_ok=True)
    (unit / "out.jsonl").write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in proven), encoding="utf-8",
                                    newline="\n")
    (unit / "failing.txt").write_text("".join(f"{c} [{code}] {m}\n" for c, code, m in failing), encoding="utf-8", newline="\n")
    not_proven = sorted({c for c, _, _ in failing if c != "-"})
    (unit / "log.md").write_text(f"Fixture {r['slug']}: {cmp.summary_line(r)}; {len(proven)} record(s) proven"
                                 f"{', not proven: ' + ', '.join(not_proven) if not_proven else ''}"
                                 f"{' (fixture problems: nothing proven)' if r['fixture_problems'] else ''}.\n"
                                 + (f"--observation-wins unused (no word failed): {', '.join(unused)}.\n" if unused else "")
                                 + (f"Observation wins: {', '.join(sorted(won))}.\n" if won else "") +
                                 f"RECORDS {len(proven)}\n", encoding="utf-8", newline="\n")
    print(f"prove {r['slug']}: {len(proven)} proven, {len(r['results']) - len(proven)} not proven; {unit}")
    return 0 if len(proven) == len(r["results"]) else 1


if __name__ == "__main__":
    sys.exit(main())
