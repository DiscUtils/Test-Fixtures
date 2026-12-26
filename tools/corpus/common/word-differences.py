#!/usr/bin/env python3
"""The words that a catalog's records state and the stored observations do not show, as a table to settle later. Runs nothing and changes no record.
Usage (from the repository root):
    word-differences.py FS --fixtures DIR --observations DIR
  --fixtures      the folder of the finished fixtures' manifests: only their observations count
  --observations  the folder of <slug>.observation.json (.corpus-work/<fs>/observe)
Writes catalog/<fs>/word-differences.tsv, one row for each case, role and fixture whose observed word is none of the stated ones
(compare.word_difference; `unobserved` is no word): case, fixture, role, stated (the words, `|` between), observed, image, likely.
  image   shared: the observation holds several cases, so the word may be a neighbour's; single: it holds this case only
  likely  for a single one, a guess from what is stored, `-` for a shared one:
            engine-fault        catalog/<fs>/observe-again.tsv names this word of the case in this fixture
            record-not-updated  the record holds no observation (`expected.observed`): its word is from before the image
            unclear             the record holds one, and it still states another word
Prints the counts. Exit 0; 2: could not run. Python 3.9+, standard library only."""
import argparse
import collections
import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import compare as cmp  # noqa: E402

REPO = Path(__file__).resolve().parents[3]
COLUMNS = ("case", "fixture", "role", "stated", "observed", "image", "likely")


def faults(path):
    """{(fixture, case, role, observed word)} of observe-again.tsv; its rows on a checker's word say so in the reason."""
    if not path.is_file():
        return set()
    with open(path, encoding="utf-8", newline="") as f:
        return {(r["slug"], r["case"], "checker" if r["reason"].startswith("checker word") else "reader", r["old_word"])
                for r in csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE)}


def rows(observation, records, wrong):
    """The rows of one observation."""
    slug, cases = observation["fixture"], observation["cases"]
    for case, seen in cases.items():
        rec = records.get(case, {})
        for role in ("reader", "checker"):
            got = seen.get(role)
            want = None if got in (None, "unobserved") else cmp.word_difference(rec, role, got)
            if want:
                likely = "-" if len(cases) > 1 else "engine-fault" if (slug, case, role, got) in wrong else \
                    "unclear" if (rec.get("expected") or {}).get("observed") else "record-not-updated"
                yield case, slug, role, "|".join(want), got, "shared" if len(cases) > 1 else "single", likely


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("fs")
    ap.add_argument("--fixtures", required=True, type=Path)
    ap.add_argument("--observations", required=True, type=Path)
    a = ap.parse_args()
    catalog = REPO / "catalog" / a.fs
    try:
        slugs = sorted(p.name[:-len(".manifest.json")] for p in a.fixtures.glob("*.manifest.json"))
        if not slugs:
            raise ValueError(f"no manifests in {a.fixtures}")
        records, wrong = cmp.load_records(catalog), faults(catalog / "observe-again.tsv")
        out = sorted(r for s in slugs for r in rows(json.loads((a.observations / f"{s}.observation.json").read_text(encoding="utf-8")), records, wrong))
    except (OSError, ValueError, KeyError, cmp.Fatal) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    (catalog / "word-differences.tsv").write_text("".join("\t".join(r) + "\n" for r in [COLUMNS, *out]), encoding="utf-8", newline="\n")
    print(f"word-differences {a.fs}: {len(out)} words of {len(slugs)} fixtures")
    for (image, role, likely), n in sorted(collections.Counter((r[5], r[2], r[6]) for r in out).items()):
        print(f"  {n:4} {image} {role} {likely}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
