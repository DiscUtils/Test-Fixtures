#!/usr/bin/env python3
"""Copy the reader and checker words of an isolated scratch fixture into a packed fixture's observation (corpus-build section 5:
a word cannot be laid on one case of a packed fixture, so it comes from a scratch fixture that holds that case alone).

Usage, from the repository root:
    python tools/corpus/common/isolate.py --observation .corpus-work/<fs>/observe/<slug>.observation.json --case ID
           --from .corpus-work/<fs>/observe/<scratch-slug>.observation.json

The scratch fixture is built and observed like any other (its packing made with pack.py --groups, one group holding the one case
and the packed fixture's settings) and is never committed. Its observation must hold the case, with the proof passing on
`subject` (exit 0) and no disagreement; its words are written into the packed observation's case entry as
`isolated: {"reader", "checker", "fixture"}`, which compare.py compares and prove.py records instead of the fixture-wide words.
Rerun after every observe of the packed fixture: observe rewrites the file.

Output: one line. Exit 0 done, 1 refused (the scratch observation does not show the case), 2 bad input. Python 3.9+, stdlib only.
"""
import argparse
import json
import sys
from pathlib import Path


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--observation", required=True)
    ap.add_argument("--case", required=True)
    ap.add_argument("--from", dest="src", required=True)
    a = ap.parse_args()
    try:
        main_obs = json.loads(Path(a.observation).read_text(encoding="utf-8"))
        iso_obs = json.loads(Path(a.src).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    target = (main_obs.get("cases") or {}).get(a.case)
    entry = (iso_obs.get("cases") or {}).get(a.case)
    if not isinstance(target, dict):
        print(f"error: {a.observation} has no case {a.case}", file=sys.stderr)
        return 2
    if not isinstance(entry, dict) or (entry.get("proof") or {}).get("subject") != 0:
        print(f"isolate {a.case}: refused, the scratch observation does not show the case (proof on subject did not pass)")
        return 1
    if len(iso_obs.get("cases") or {}) != 1:
        print(f"isolate {a.case}: refused, the scratch fixture {iso_obs.get('slug')} holds more than one case")
        return 1
    if any("accepted" not in d for d in iso_obs.get("disagreements") or []):
        print(f"isolate {a.case}: refused, the scratch fixture {iso_obs.get('slug')} has disagreements")
        return 1
    target["isolated"] = {"reader": entry.get("reader"), "checker": entry.get("checker"), "fixture": iso_obs.get("fixture")}
    Path(a.observation).write_text(json.dumps(main_obs, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(f"isolate {a.case}: reader {entry.get('reader')}, checker {entry.get('checker')} from {iso_obs.get('slug')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
