#!/usr/bin/env python3
"""Fix-scope gate: a settle or fix unit may change only the records it was given.

Usage:
    python tools/corpus/common/check-fix-scope.py --fix-list <list> --before <before.jsonl> --after <after.jsonl>
           [--allow-new] [--open-only] [--changed-out <file>] [--verbose]
(--verbose: every OUT-OF-SCOPE and UNTOUCHED line; by default at most 5 of each, then a count)

Fix list: one record ID per line (`#` comments and blank lines ignored); `+<ID>` allows a new record with that ID (a fix that splits a
record). --allow-new allows any new record (a settle adds the forms that were missing). Records are matched by `id`; a record is
changed when any field differs. A record of --before missing from --after is always out of scope: a case that
is none after all stays as given and gets a row in back.tsv, from which merge.py moves it.
--open-only (the dispute unit driver.py creates): the only allowed change is appending `open` entries of kind `dispute`.
Prints `OUT-OF-SCOPE <ID>: <what>` for each change the list does not allow and `UNTOUCHED <ID>` on stderr for listed records the
unit did not change. --changed-out writes the IDs of the changed and added records, one per line: the records of the one re-review.
Exit 1 on any out-of-scope change, 2 on bad input, else 0. Python 3.9+, stdlib only.

Example: a settle given T-VAL-DIR-001 to T-VAL-DIR-003 that corrects T-VAL-DIR-002 and adds T-GRD-DIR-004 passes with those three in the
list (one per line) and --allow-new; changing T-VAL-OPS-001 fails.
"""
import argparse
import json
import sys


def load(path):
    out = {}
    with open(path, encoding="utf-8") as fh:
        for n, line in enumerate(fh, 1):
            if not line.strip():
                continue
            try:
                r = json.loads(line)
            except json.JSONDecodeError as e:
                raise SystemExit(f"error: {path}:{n}: not JSON ({e})")
            if not isinstance(r, dict) or "id" not in r:
                raise SystemExit(f"error: {path}:{n}: record without id")
            if r["id"] in out:
                raise SystemExit(f"error: {path}:{n}: id {r['id']} twice")
            out[r["id"]] = r
    return out


def open_only_ok(b, a):
    """a differs from b only by `open` entries of kind dispute appended"""
    old, new = b.get("open") or [], a.get("open") or []
    rest = lambda r: {k: v for k, v in r.items() if k != "open"}
    return rest(b) == rest(a) and new[:len(old)] == old and all(isinstance(e, dict) and e.get("kind") == "dispute" for e in new[len(old):])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--fix-list", required=True)
    ap.add_argument("--before", required=True)
    ap.add_argument("--after", required=True)
    ap.add_argument("--allow-new", action="store_true")
    ap.add_argument("--open-only", action="store_true")
    ap.add_argument("--changed-out")
    ap.add_argument("--verbose", action="store_true")
    a =ap.parse_args()
    listed, new = set(), set()
    with open(a.fix_list, encoding="utf-8") as fh:
        for line in fh:
            parts = line.split("#", 1)[0].split()
            if len(parts) > 1:
                print(f"error: fix list line {line.strip()!r}: one record ID per line (claim paths are not used)", file=sys.stderr)
                return 2
            if parts:
                (new if parts[0].startswith("+") else listed).add(parts[0].lstrip("+"))
    if not (listed or new):
        print("error: empty fix list", file=sys.stderr)
        return 2
    before, after = load(a.before), load(a.after)
    bad, changed = [], []
    for rid in sorted(set(before) | set(after)):
        if rid not in after:
            bad.append(f"OUT-OF-SCOPE {rid}: removed (keep the record as given, with a row in back.tsv)")
        elif rid not in before:
            if (rid in new or a.allow_new) and not a.open_only:
                changed.append(rid)
            else:
                bad.append(f"OUT-OF-SCOPE {rid}: added")
        elif before[rid] != after[rid]:
            if rid not in listed:
                bad.append(f"OUT-OF-SCOPE {rid}: changed")
            elif a.open_only and not open_only_ok(before[rid], after[rid]):
                bad.append(f"OUT-OF-SCOPE {rid}: changed beyond appending `open` entries of kind dispute")
            else:
                changed.append(rid)
    untouched = sorted((listed | new) - set(changed))
    cap = None if a.verbose else 5
    for rid in untouched[:cap]:
        print(f"UNTOUCHED {rid}", file=sys.stderr)
    if cap and len(untouched) > cap:
        print(f"UNTOUCHED ... {len(untouched) - cap} more (--verbose lists all)", file=sys.stderr)
    for line in bad[:cap]:
        print(line)
    if cap and len(bad) > cap:
        print(f"OUT-OF-SCOPE ... {len(bad) - cap} more (--verbose lists all)")
    if a.changed_out:
        with open(a.changed_out, "w", encoding="utf-8", newline="\n") as fh:
            fh.write("".join(f"{r}\n" for r in changed))
    print(f"{len(changed)} record(s) changed or added, {len(bad)} out of scope", file=sys.stderr)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
