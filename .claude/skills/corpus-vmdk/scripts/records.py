#!/usr/bin/env python3
"""records.py [--write] [SLUG ...]: what the built images hold against the records of catalog/vmdk/cases.jsonl. A record's `shows`, `still_reads`, `fails` and `lenient_answer` name the
byte pattern of its example run (0x11, R(700)); the images hold bytes of the content generator. This gives the sentences that fit the image: `shows` from the design, the others with the
byte values taken out, or the design's `say`. finish.py puts them into expect.tsv and the readme. Without --write the changes to the records are printed; with it they are made in
cases.jsonl (step 5's decision), one record at a time and nothing else in it."""
import json, re, sys
import place
import designs
NAMES = {"still_reads": "still_reads", "fails": "fails", "lenient": "lenient_answer"}


def plain(text):
    """a sentence without the example's bytes"""
    t = re.sub(r"\s*\((?:0x[0-9a-fA-F]{2}|R\(\d+\))\)", "", text); t = re.sub(r"\b0x[0-9a-fA-F]{2}\b(?! *-)|\bR\(\d+\)", "what was written", t); t = re.sub(r"what was written(?:(?:, | and )what was written)+", "what was written", t)
    return t.replace("they are what was written", "they are as written").rstrip(". ") if t != text else text
def sentences(x, cases):
    """{case: {shows, fails, still_reads, lenient}} of a fixture; None where there is none"""
    whole = {"fails": "none", "still_reads": "the whole disk"} if x["disk"] and not x["refuses"] and all(r[2] != "error" for r in x["disk"].runs) else {}      # of a broken disk that reads
    return {c: {"shows": designs.shows(x["disk"]), **{k: x["say"].get(k) or (plain(v) if (v := cases[c]["expected"].get(name)) else whole.get(k) if "-VAL-" not in c else None) for k, name in NAMES.items()}} for c in x["cases"]}


def main(write, slugs):
    path = place.ROOT / "catalog/vmdk/cases.jsonl"; lines = path.read_text(encoding="utf-8").splitlines(); recs = [json.loads(l) for l in lines]; cases = {r["id"]: r for r in recs}; changed = 0; seen = set()
    for s in designs.chosen(slugs):
        x = designs.FIX[s]
        for c, t in sentences(x, cases).items():
            e = cases[c]["expected"]; new = {k: v for k, v in ({"shows": t["shows"] if x["disk"] else None} | {name: t[k] for k, name in NAMES.items()}).items() if v and v != e.get(k) and (k == "shows" or k in e)}
            if c in seen or not new: continue
            seen.add(c); changed += 1; e.update(new); print(c, s, *(f"\n  {k}: {v}" for k, v in new.items()))
    if write and changed: path.write_text("".join((json.dumps(r, ensure_ascii=False) if r["id"] in seen else l) + "\n" for r, l in zip(recs, lines)), encoding="utf-8", newline="\n")
    print(f"records: {changed} {'changed' if write else 'would change'}")


if __name__ == "__main__":
    write = "--write" in sys.argv
    with place.lock("catalog"): main(write, [a for a in sys.argv[1:] if a != "--write"])
