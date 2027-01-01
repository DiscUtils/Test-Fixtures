#!/usr/bin/env python3
"""Compare a fixture's observation with the catalog's expectations (fixture.md section 7).

Usage:
    python tools/corpus/common/compare.py --manifest images/<fmt>/<slug>.manifest.json
           --observation .corpus-work/<fmt>/observe/<slug>.observation.json --catalog catalog/<fmt> [--report FILE] [--verbose]

For every case the fixture's build record aims at (<slug>.build.json `cases_introduced` beside the manifest, under today's names; without
a build record, every case of the tally with a `proof`): a case passes when it is in <catalog>/cases.jsonl, the observation says
`present` is true, the proof failed on `control`, its `reader` word fits the record's `expected` (word_fits), and its entry in the
tally (the manifest's `tally`, the record of what the fixture holds) resolves (fixturelib.case_problems: its file is one of the
manifest's images, its `at` is a line of the view or `volume` with the view's volume line first, the proof's fields are keys of that
line or facts at `at`, the proof's `contains` lines are in the dump). Details of the rules:
  * The proof (conventions section 4): the observation's `proof` is {"subject": exit, "control": exit or null}. No `proof` fails the
    case (proof-missing); a control that exits 0 fails it (control-passes: the proof proves nothing); a null control (the case has
    none) is not checked. A volume case's control can be the copy after the checker ("control_from": "checked"), with the same rule.
  * A reader word that does not fit fails (reader-word), and so does none at all (reader-missing), unless the design accepts the word
    (an entry of the observation's `disagreements` with `accepted`).
  * What a checker said stays in the observation and fails nothing.
  * A refusal that the record says (`refuses`) passes, and `present` is not required then: the form is on the image, the reader will
    not load it. Its claims still have to resolve. The same for an accepted `hangs` or `crashes`.
  * A case that is not in the catalog, has no entry in the observation, or none in the tally, fails (catalog-missing, obs-missing,
    tally-missing).
Fixture level: an image whose `sha256_before` differs from `sha256_after` (image-changed), an image of the manifest the observation
does not hash (image-unobserved), any `disagreements` entry that the design does not accept (disagreement), a slug that differs (slug-mismatch) fail the fixture.
`dump_self_inconsistent` entries (the dump contradicts itself: its rendering of a field disagrees with its own raw value, fixture.md
section 7) are counted and do not fail; an entry without `path`, `fact`, `raw`, `rendered` and `cause` fails the fixture
(dump-self-inconsistent-shape).

Output: `compare <slug>: N cases, P pass, F fail`, followed by `, K fixture problem(s)` and `, D dump
self-inconsistent` when there are some; details with --verbose or in --report FILE (one `slug case [code] message` line each). Exit 0
when nothing failed, 1 on any failure, 2 when it could not run (no tally). Python 3.9+, standard library only.
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import casebook  # noqa: E402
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


NO_RETURN = ("hangs", "crashes")   # reader words of a kernel that does not come back (record-format section 7): no reader copies them
# the reader words that are as a record's `expected.result` says: of a sound image, and of a broken one
FITS = {"reads-as-valid": {"reads-as-valid", "warn-continue", "uses-redundant-copy"}, "error-on-access": {"error-on-access", "goes-read-only"}, "refuses": {"refuses"}}
FITS_SOUND, FITS_BROKEN = {"read-only-only"}, {"not-detected"}   # beside those of `reads-as-valid`


def expected_result(rec):
    """The record's `expected.result`; `reads-as-valid` where it has none, or there is no record."""
    return ((rec or {}).get("expected") or {}).get("result") or "reads-as-valid"


def word_fits(case, rec, word):
    """Whether what the reader did, one of the reader words of record-format section 7, is as the case's record says. NO_RETURN never is: the
    design has to accept it."""
    result = expected_result(rec)
    return word in FITS.get(result, ()) or result == "reads-as-valid" and word in (FITS_BROKEN if casebook.is_broken(case) else FITS_SOUND)


def accepted_word(obs, case, word):
    """Whether the design accepts the reader word of the case, as observe.py wrote it into the `disagreements`."""
    return any(isinstance(d, dict) and d.get("accepted") and str(d.get("what", "")).startswith(f"reader word of {case}: {word}") for d in obs.get("disagreements") or [])


DSI_KEYS = ("path", "fact", "raw", "rendered", "cause")


def compare(manifest_path, observation_path, catalog):
    """The comparison of one fixture: a dict with slug, lines [(case or "-", code, message)], counts, fixture_problems,
    self_inconsistent, results {case: "pass" | "fail"}, records {case: record}, manifest, tally, cases (the cases
    compared), observation. Raises Fatal when it cannot run."""
    manifest = load_json(manifest_path)
    obs = load_json(observation_path)
    if not (Path(catalog) / "cases.jsonl").is_file():
        raise Fatal(f"no cases.jsonl in {catalog}")
    try:
        recs = casebook.cases(catalog)
    except (ValueError, KeyError) as e:
        raise Fatal(f"{Path(catalog) / 'cases.jsonl'}: {e}")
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

    images = [e for e in manifest.get("images", []) if isinstance(e, dict) and isinstance(e.get("file"), str)]
    image_names = [e["file"] for e in images]
    image_file = next((e["file"] for e in images if e.get("role") == "image"), None)
    views = [v for v in manifest.get("views", []) if isinstance(v, dict) and isinstance(v.get("file"), str)]
    view_lines = fl.load_view(folder / views[0]["file"]) if views else None
    dumps = [d["file"] for d in manifest.get("dumps", []) if isinstance(d, dict) and isinstance(d.get("file"), str)]
    dump_text = (folder / dumps[0]).read_bytes().decode("utf-8", "replace") if dumps and (folder / dumps[0]).is_file() else None
    facts = {e.get("file"): (e.get("volume") or {}, e.get("objects") or {}) for e in tally.get("images") or [] if isinstance(e, dict)}

    counts = {"pass": 0, "fail": 0}
    results = {}
    obs_cases = obs.get("cases") if isinstance(obs.get("cases"), dict) else {}
    for cid in targets:
        problems = []
        rec = recs.get(cid)
        o = obs_cases.get(cid)
        if rec is None:
            problems.append(("catalog-missing", "the case is not in the catalog"))
        if not isinstance(o, dict):
            problems.append(("obs-missing", "the observation has no entry for the case"))
        if rec is not None and isinstance(o, dict):
            word = o.get("reader")
            no_view = word == "refuses" == expected_result(rec) or word in NO_RETURN and accepted_word(obs, cid, word)
            if o.get("present") is not True and not no_view:
                problems.append(("not-present", "the observation says the case is not present"))
            proof = o.get("proof")
            if not isinstance(proof, dict) or "subject" not in proof:
                problems.append(("proof-missing", "the observation holds no proof exit codes ({subject, control})"))
            elif proof.get("control") == 0:
                problems.append(("control-passes", "the proof exits 0 on control: it does not tell the case apart"))
            if word is None:
                problems.append(("reader-missing", f"the record says {expected_result(rec)}, and the observation has no reader word"))
            elif not word_fits(cid, rec, word) and not accepted_word(obs, cid, word):
                problems.append(("reader-word", f"the record says {expected_result(rec)}, observed {word!r}"))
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
        else:
            counts["pass"] += 1
            results[cid] = "pass"
    return {"slug": slug, "lines": lines, "counts": counts, "fixture_problems": fixture_problems,
            "self_inconsistent": self_inconsistent, "results": results, "records": recs, "manifest": manifest, "tally": tally,
            "cases": targets, "observation": obs}


def summary_line(r):
    c = r["counts"]
    return (f"compare {r['slug']}: {len(r['results'])} cases, {c['pass']} pass, {c['fail']} fail"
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
        Path(a.report).write_text(text, encoding="utf-8", errors="backslashreplace", newline="\n")
    if a.verbose:
        sys.stdout.write(text)
    print(summary_line(r))
    return 1 if r["counts"]["fail"] or r["fixture_problems"] else 0


if __name__ == "__main__":
    sys.exit(main())
