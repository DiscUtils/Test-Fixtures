#!/usr/bin/env python3
"""catalog/lvm/break-changes.jsonl: what the catalog's records of broken forms have to change to, one line per break, for the session that owns
the catalog to check and apply. Written from the designs' source and the observations; nothing in it is typed by hand.

Usage: break-changes.py            write it, and print the counts
Also catalog/lvm/case-words.tsv: the cases (no rules) whose image gives another word than the record expects, with the design's reason, or that of etc/word-reasons.tsv
(case, role, reason).

A line: id, n (the element of the record's `break`), image (null: not built), template, base and edits (as in break-recipes.json: the image's
recipe), checksum, was {base, edits} (null when the recipe is the catalog's), shows, seen {reader, checker} (the words of the image's
observation), expected {reader: [...], checker: [...]} (the record's), differs [the roles whose word the record does not expect], accepted
[the design's reasons]. A break is there when its recipe or a word differs. An `edits` element {"py": ...} is lvmedit.py's `py:`."""
import collections
import importlib.util
import json
import sys
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("make_designs", HERE / "make-designs.py")
md = importlib.util.module_from_spec(spec)
spec.loader.exec_module(md)
sys.path.insert(0, str(HERE.parents[3] / "tools" / "corpus" / "common"))
import compare as cmp  # noqa: E402

OBSERVED = HERE.parents[3] / ".corpus-work" / "lvm" / "observe"


def main():
    inv = {d["id"]: d for d in map(json.loads, (md.CAT / "invariants.jsonl").read_text(encoding="utf-8").splitlines())}
    ran = {(r["id"], r["n"]): r for r in json.loads((md.CAT / "break-recipes.json").read_text(encoding="utf-8"))}
    out, count = [], collections.Counter()
    for rec in md.read_breaks():
        if rec.get("trial"):
            continue
        key = (rec["id"], rec["n"])
        d = md.broken(rec, inv)
        seen, differs = None, []
        f = OBSERVED / f"{d['slug']}.observation.json"
        if f.is_file() and (md.IMAGES / f"{d['slug']}.build.json").is_file():
            x = json.loads(f.read_text(encoding="utf-8"))["cases"].get(rec["id"], {})
            seen = {r: x.get(r) for r in ("reader", "checker")}
            differs = [r for r, w in seen.items() if w not in (None, "unobserved") and cmp.word_difference(inv[rec["id"]], r, w)]
        old = ran.get(key, {"base": None, "edits": []})      # make-designs.py EXTRA
        own = rec["edits"] != old["edits"] or rec["base"] != old["base"]
        count["breaks"] += 1
        count["own recipe"] += own
        count["another word"] += bool(differs)
        count["not observed"] += seen is None
        if own or differs:
            exp = inv[rec["id"]].get("expected") or {}
            out.append({"id": rec["id"], "n": rec["n"], "image": d["slug"] if seen else None, "template": rec["template"], "base": rec["base"], "edits": rec["edits"],
                        "checksum": rec["checksum"], "was": {"base": old["base"], "edits": old["edits"]} if own else None, "shows": d["shows"][rec["id"]],
                        "seen": seen, "expected": {r: sorted(cmp.words(exp.get(r))) for r in ("reader", "checker")}, "differs": differs,
                        "accepted": [a["reason"] for a in d.get("accepted", []) if a["text"].startswith("reader word") or a["text"].startswith("checker word")]})
    (md.CAT / "break-changes.jsonl").write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in out), encoding="utf-8", newline="\n")
    cases = {d["id"]: d for d in map(json.loads, (md.CAT / "cases.jsonl").read_text(encoding="utf-8").splitlines())}
    said = {tuple(x[:2]): x[2] for x in (ln.split("\t") for ln in (HERE / "etc" / "word-reasons.tsv").read_text(encoding="utf-8").splitlines()[1:])}
    rows = ["case\timage\trole\tseen\texpected\treason"]
    for f in sorted((md.CAT / "designs").glob("lvm-*.json")):
        seen = OBSERVED / f"{f.stem}.observation.json"
        if "-inv-" in f.stem or not seen.is_file():
            continue
        why = {a["text"]: a["reason"] for a in json.loads(f.read_text(encoding="utf-8")).get("accepted", [])}
        for c, x in sorted(json.loads(seen.read_text(encoding="utf-8"))["cases"].items()):
            for r in ("reader", "checker"):
                w = x.get(r)
                if c in cases and "-INV-" not in c and w not in (None, "unobserved") and cmp.word_difference(cases[c], r, w):
                    line = f"{r} word of {c}: {w}"
                    rows.append("\t".join([c, f.stem, r, w, " ".join(sorted(cmp.words((cases[c].get("expected") or {}).get(r)))),
                                           next((v for t, v in why.items() if t in line or line in t), said.get((c, r), ""))]))
    (md.CAT / "case-words.tsv").write_text("\n".join(rows) + "\n", encoding="utf-8", newline="\n")
    print(f"case-words: {len(rows) - 1} line(s)")
    print(f"break-changes: {len(out)} line(s); " + ", ".join(f"{v} {k}" for k, v in count.items()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
