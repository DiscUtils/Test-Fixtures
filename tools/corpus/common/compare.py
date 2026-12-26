#!/usr/bin/env python3
"""Compare a fixture's observation with the catalog's expectations (fixture.md section 7).

Usage:
    python tools/corpus/common/compare.py --manifest images/<fmt>/<slug>.manifest.json
           --observation .corpus-work/<fmt>/observe/<slug>.observation.json --catalog catalog/<fmt> [--report FILE] [--verbose]

For every case the fixture's build record aimed at (<slug>.build.json `cases` beside the manifest; without a build record, every
case of the tally with a `proof`): the record is looked up in <catalog>/cases.jsonl, else invariants.jsonl; its expectation is
`expected.observed` when there is one, else `expected` (key by key: a word missing from `observed` is taken from `expected`). A case
passes when the observation says `present` is true, the proof failed on `control`, its `reader` and `checker` words equal the
expected words, and its entry in the tally (the manifest's `tally`, the record of what the fixture holds) resolves
(fixturelib.case_problems: its file is one of the manifest's images, its `at` is a line of the view or `volume` with the view's
volume line first, the proof's fields are keys of that line or facts at `at`, the proof's `contains` lines are in the dump). Details
of the rules:
  * The proof (conventions section 4): the observation's `proof` is {"subject": exit, "control": exit or null}. No `proof` fails the
    case (proof-missing); a control that exits 0 fails it (control-passes: the proof proves nothing); a null control (the case has
    none) is not checked. A volume case's control can be the copy after the checker ("control_from": "checked"), with the same rule.
  * A packed fixture (more than one case) has one reader mount and one checker run for all its cases, so a word cannot be laid on
    one case (corpus-build section 5). There a word that differs from the expectation fails as reader-word-packed /
    checker-word-packed: diagnose it on an isolated scratch fixture first. When the observation's case entry holds `isolated`
    ({"reader", "checker", "fixture"}: the words of that scratch fixture), those words are compared instead.
  * An expected word the observation does not have fails as reader-missing / checker-missing, also where the format says that no
    checker run read the case (`"unchecked": true`); without an expected word such a case passes. A case with neither a checker word
    nor `unchecked` fails when the checker ran (checker-lost).
  * An expected word `unobserved` is not a failure: the case is counted as `unobserved` (unless something else fails).
  * A refusal expected and observed (`refuses` as the expected reader word, the same in the observation) passes, and `present` is not
    required then: the form is on the image, the reader will not load it. Its claims still have to resolve. The same for `hangs` and
    `crashes`.
  * An invariant's `expected.reader` / `expected.checker` are lists of entries ({"path", "action", ...}; record-format section 3). One
    observation holds one word per role, so the case passes the role when the word equals the action of ANY entry (`not-detected`:
    `reads-as-valid`, `no-change`; a case whose
    entries are all `unobserved` is `unobserved`). An `observed` of an invariant may hold words, or lists of entries, the same way.
    A role the expectation does not mention (a format with no checker) is not compared.
  * A case that is not in the catalog, has no entry in the observation, or none in the tally, fails (catalog-missing, obs-missing,
    tally-missing).
Fixture level: an image whose `sha256_before` differs from `sha256_after` (image-changed), an image of the manifest the observation
does not hash (image-unobserved), any `disagreements` entry that the design does not accept (disagreement), a slug that differs (slug-mismatch) fail the fixture.
`dump_self_inconsistent` entries (the dump contradicts itself: its rendering of a field disagrees with its own raw value, fixture.md
section 7) are counted and do not fail; an entry without `path`, `fact`, `raw`, `rendered` and `cause` fails the fixture
(dump-self-inconsistent-shape).

Output: `compare <slug>: N cases, P pass, F fail, U unobserved`, followed by `, K fixture problem(s)` and `, D dump
self-inconsistent` when there are some; details with --verbose or in --report FILE (one `slug case [code] message` line each). Exit 0
when nothing failed, 1 on any failure, 2 when it could not run (no tally). prove.py calls compare() directly. Python 3.9+, standard
library only.
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fixturelib as fl  # noqa: E402
import tally as tl  # noqa: E402


class Fatal(Exception):
    pass


def load_json(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except OSError as e:
        raise Fatal(f"cannot read {path}: {e}")
    except json.JSONDecodeError as e:
        raise Fatal(f"{path}: not JSON: {e}")


def load_records(catalog):
    recs = {}
    found = False
    for name in ("cases.jsonl", "invariants.jsonl"):
        p = Path(catalog) / name
        if not p.is_file():
            continue
        found = True
        for n, line in enumerate(p.read_text(encoding="utf-8").split("\n"), 1):
            if line.strip():
                try:
                    r = json.loads(line)
                except json.JSONDecodeError as e:
                    raise Fatal(f"{p}:{n}: not JSON: {e}")
                if isinstance(r, dict) and "id" in r:
                    recs[r["id"]] = r
    if not found:
        raise Fatal(f"no cases.jsonl or invariants.jsonl in {catalog}")
    return recs


def words(v):
    """The acceptable words of an expectation value: a word, a list of words, an entry or a list of entries ({"action": word})."""
    if isinstance(v, str):
        return {v}
    if isinstance(v, dict):
        return {v["action"]} if isinstance(v.get("action"), str) else set()
    if isinstance(v, list):
        out = set()
        for e in v:
            out |= words(e)
        return out
    return set()


def expectation(rec, role):
    """The words the record expects for `role`: expected.observed when it holds the role, else expected."""
    exp = rec.get("expected")
    if not isinstance(exp, dict):
        return set()
    obs = exp.get("observed")
    if isinstance(obs, dict) and role in obs:
        return words(obs[role])
    return words(exp.get(role))


NO_RETURN = ("hangs", "crashes")   # reader words of a kernel that does not come back (record-format section 7): no reader copies them
NOTICES_NOTHING = {"reader": "reads-as-valid", "checker": "no-change"}   # what an observation says where an invariant says `not-detected`


def word_difference(rec, role, got):
    """The words the record states for the role, sorted, when the observed word `got` is none of them; None when it is one, or the record
    states none or only `unobserved`. An invariant's `not-detected` is the word of a program that notices nothing (NOTICES_NOTHING)."""
    want = expectation(rec, role)
    if not want or want == {"unobserved"} or got in want or "not-detected" in want and got == NOTICES_NOTHING[role]:
        return None
    return sorted(want)


DSI_KEYS = ("path", "fact", "raw", "rendered", "cause")


def compare(manifest_path, observation_path, catalog):
    """The comparison of one fixture: a dict with slug, lines [(case or "-", code, message)], counts, fixture_problems,
    self_inconsistent, results {case: "pass" | "fail" | "unobserved"}, records {case: record}, manifest, tally, cases (the cases
    compared), observation. Raises Fatal when it cannot run."""
    manifest = load_json(manifest_path)
    obs = load_json(observation_path)
    recs = load_records(catalog)
    if not isinstance(manifest, dict) or not isinstance(obs, dict):
        raise Fatal("the manifest and the observation must be JSON objects")
    slug = manifest.get("fixture")
    if not isinstance(slug, str):
        raise Fatal(f"{manifest_path}: no fixture")
    folder = Path(manifest_path).resolve().parent
    tally_file = next((e.get("file") for e in manifest.get("tally") or [] if isinstance(e, dict)), f"{slug}.tally.json")
    tally = load_json(folder / tally_file)
    if not isinstance(tally, dict) or not isinstance(tally.get("cases"), dict):
        raise Fatal(f"the tally of {slug} has no cases")
    build_path = folder / f"{slug}.build.json"
    build = load_json(build_path) if build_path.is_file() else {}
    aimed = fl.aimed_cases(build) if isinstance(build, dict) else []
    targets = aimed or sorted(c for c, e in tally["cases"].items() if isinstance(e, dict) and e.get("proof"))

    lines = []  # (case or "-", code, message)
    fixture_problems = 0

    def fixture_problem(code, msg):
        nonlocal fixture_problems
        fixture_problems += 1
        lines.append(("-", code, msg))

    if obs.get("fixture") != slug:
        fixture_problem("fixture-mismatch", f"the observation is of {obs.get('fixture')!r}")
    obs_images = obs.get("images") if isinstance(obs.get("images"), dict) else {}
    for im in manifest.get("images", []):
        f = im.get("file") if isinstance(im, dict) else None
        o = obs_images.get(f)
        if not isinstance(o, dict):
            fixture_problem("image-unobserved", f"{f}: the observation holds no hashes of it")
        elif o.get("sha256_before") != o.get("sha256_after") or not o.get("sha256_before"):
            fixture_problem("image-changed", f"{f}: sha256_before {str(o.get('sha256_before'))[:12]} != sha256_after "
                                             f"{str(o.get('sha256_after'))[:12]}")
    for d in obs.get("disagreements") or []:
        if isinstance(d, dict) and d.get("accepted"):
            lines.append(("-", "accepted", json.dumps(d, ensure_ascii=False)[:200]))
            continue
        fixture_problem("disagreement", json.dumps(d, ensure_ascii=False)[:200])
    self_inconsistent = 0
    for d in obs.get("dump_self_inconsistent") or []:
        missing = [k for k in DSI_KEYS if not (isinstance(d, dict) and isinstance(d.get(k), str) and d[k].strip())]
        if missing:
            fixture_problem("dump-self-inconsistent-shape", f"an entry lacks {', '.join(missing)}: "
                                                            f"{json.dumps(d, ensure_ascii=False)[:120]}")
        else:
            self_inconsistent += 1
            lines.append(("-", "dump-self-inconsistent", f"{d['path']} {d['fact']}: raw {d['raw']} rendered {d['rendered']!r} "
                                                         f"({d['cause'][:80]})"))
    packed = len(targets) > 1

    images = [e for e in manifest.get("images", []) if isinstance(e, dict) and isinstance(e.get("file"), str)]
    image_names = [e["file"] for e in images]
    image_file = next((e["file"] for e in images if e.get("role") == "image"), None)
    views = [v for v in manifest.get("views", []) if isinstance(v, dict) and isinstance(v.get("file"), str)]
    view_lines = fl.load_view(folder / views[0]["file"]) if views else None
    dumps = [d["file"] for d in manifest.get("dumps", []) if isinstance(d, dict) and isinstance(d.get("file"), str)]
    dump_text = (folder / dumps[0]).read_bytes().decode("utf-8", "replace") if dumps and (folder / dumps[0]).is_file() else None
    facts = {e.get("file"): (e.get("volume") or {}, e.get("objects") or {}) for e in tally.get("images") or [] if isinstance(e, dict)}

    counts = {"pass": 0, "fail": 0, "unobserved": 0}
    results = {}
    obs_cases = obs.get("cases") if isinstance(obs.get("cases"), dict) else {}
    for cid in targets:
        problems = []
        unobserved = False
        rec = recs.get(cid)
        o = obs_cases.get(cid)
        if rec is None:
            problems.append(("catalog-missing", "the case is not in the catalog"))
        if not isinstance(o, dict):
            problems.append(("obs-missing", "the observation has no entry for the case"))
        if rec is not None and isinstance(o, dict):
            iso = o.get("isolated") if isinstance(o.get("isolated"), dict) else None
            word = iso if iso is not None else o
            exp_reader = expectation(rec, "reader")
            refusal = word.get("reader") in exp_reader & {"refuses", *NO_RETURN}
            if o.get("present") is not True and not refusal:
                problems.append(("not-present", "the observation says the case is not present"))
            proof = o.get("proof")
            if not isinstance(proof, dict) or "subject" not in proof:
                problems.append(("proof-missing", "the observation holds no proof exit codes ({subject, control})"))
            elif proof.get("control") == 0:
                problems.append(("control-passes", "the proof exits 0 on control: it does not tell the case apart"))
            if obs.get("checker_run") and "checker" not in o and o.get("unchecked") is not True:
                problems.append(("checker-lost", "the checker ran, and the case has neither a word nor `unchecked`"))
            for role in ("reader", "checker"):
                want = expectation(rec, role)
                if not want:
                    continue  # nothing expected of this role (no checker)
                got = word.get(role)
                if want == {"unobserved"}:
                    unobserved = True
                elif got is None:   # its own code: no observed word there is to win over the expectation (prove.py)
                    problems.append((role + "-missing", f"expected {' or '.join(sorted(want))}, and the observation has no {role} word"
                                     + (" (no checker run read what makes the case)" if o.get("unchecked") is True and role == "checker" else "")))
                elif word_difference(rec, role, got):
                    if packed and iso is None:
                        problems.append((role + "-word-packed", f"expected {' or '.join(sorted(want))}, observed {got!r} in a "
                                         "packed fixture: diagnose on an isolated scratch fixture (corpus-build section 5)"))
                    else:
                        problems.append((role + "-word", f"expected {' or '.join(sorted(want))}, observed {got!r}"
                                         + (f" (isolated, {iso.get('fixture')})" if iso is not None else "")))
        entry = tally["cases"].get(cid)
        if entry is None:
            problems.append(("tally-missing", "the tally has no entry for the case"))
        else:
            vf, of = facts.get(entry.get("file", image_file) if isinstance(entry, dict) else None, ({}, {}))
            problems += fl.case_problems(cid, entry, image_names, image_file, view_lines, vf, of, dump_text, tl.view_path_of(manifest.get("catalog")),
                                         fl.replayed(manifest.get("catalog"), (views or [{}])[0].get("mount")))
        if problems:
            counts["fail"] += 1
            results[cid] = "fail"
            lines += [(cid, c, m) for c, m in problems]
        elif unobserved:
            counts["unobserved"] += 1
            results[cid] = "unobserved"
            lines.append((cid, "unobserved", "the expectation is unobserved; not compared"))
        else:
            counts["pass"] += 1
            results[cid] = "pass"
    return {"slug": slug, "lines": lines, "counts": counts, "fixture_problems": fixture_problems,
            "self_inconsistent": self_inconsistent, "results": results, "records": recs, "manifest": manifest, "tally": tally,
            "cases": targets, "observation": obs}


def summary_line(r):
    c = r["counts"]
    return (f"compare {r['slug']}: {len(r['results'])} cases, {c['pass']} pass, {c['fail']} fail, {c['unobserved']} unobserved"
            + (f", {r['fixture_problems']} fixture problem(s)" if r["fixture_problems"] else "")
            + (f", {r['self_inconsistent']} dump self-inconsistent" if r["self_inconsistent"] else ""))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--observation", required=True)
    ap.add_argument("--catalog", required=True)
    ap.add_argument("--report")
    ap.add_argument("--verbose", action="store_true")
    a = ap.parse_args()
    try:
        r = compare(a.manifest, a.observation, a.catalog)
    except Fatal as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    text = "".join(f"{r['slug']} {c} [{code}] {m}\n" for c, code, m in r["lines"])
    if a.report:
        Path(a.report).write_text(text, encoding="utf-8", newline="\n")
    if a.verbose:
        sys.stdout.write(text)
    print(summary_line(r))
    return 1 if r["counts"]["fail"] or r["fixture_problems"] else 0


if __name__ == "__main__":
    sys.exit(main())
