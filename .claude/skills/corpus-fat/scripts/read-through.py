#!/usr/bin/env python3
"""Reads the stored images whose edits do a writer's work, or were checked by eye, with the right reader: is every file there with the content meant for it?

    read-through.py [--write] [SLUG ...]     checks the column `read` of catalog/fat/departures.tsv; --write fills it

The images are those of the rows of departures.tsv that `record-departures.py` cannot read by itself: a reason that begins with `the field editor`, `an edit`
or `the record says the place`. A file is as meant when all its bytes are the generator's for the identity and place that its first line names, or those of the
design's `content`. The rest is named (`other: <path> why`): in a break that is the damage. A volume that Linux refuses is read with the leniency of
refused-trees.tsv, a break that it refuses with the mistake of its row in the plan. In WSL, from the repository root. Exit 1 when a row's text is not what the image gives, or an image is not finished. Standard library only."""
import csv
import hashlib
import json
import re
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
sys.path[:0] = [str(HERE), str(REPO / "tools" / "corpus" / "phase2"), str(REPO / "tools" / "corpus" / "common")]
import fixturelib as fl  # noqa: E402  (it sets the memory limit)
import content  # noqa: E402
import finished  # noqa: E402
from fatread import Reader  # noqa: E402
from wrongreaders import design_options  # noqa: E402

CATALOG = REPO / "catalog" / "fat"
TABLE = CATALOG / "departures.tsv"
OURS = ("the field editor", "an edit", "the record says the place")
FIRST = re.compile(rb"([0-9a-f]{16}) [0-9a-f]{8} (/[^\n]*?) *\n")


def generated(data, seed, known):
    m = FIRST.match(data)
    if not m:                                                      # shorter than a line: its own path is the identity
        return len(data) < 64 and content.stream(seed, known[0], 0, len(data), 2) == data
    at, said = int(m[1], 16), m[2].decode("utf-8", "replace")      # a line has room for 46 bytes of the identity: a longer one is looked up
    return any(content.stream(seed, i, at, len(data), 2) == data for i in {said, *(k for k in known if k.startswith(said[:40]))})


def mapped(data, ranges):
    at = 0
    for x in ranges:
        part = data[x["offset"]:x["offset"] + x["length"]]
        if x["offset"] != at or len(part) != x["length"]:
            return False
        at += x["length"]
        good = {"zero": lambda: not any(part), "other": lambda: "sha256" in x and hashlib.sha256(part).hexdigest() == x["sha256"] or "byte" in x and part == bytes([x["byte"]]) * len(part),
                "content": lambda: "identity" in x and part == content.stream(x["_seed"], x["identity"], x.get("at", x["offset"]), len(part), 2)}.get(x["kind"])
        if not good or not good():
            return False
    return at == len(data)


def hashed(ranges, seed):
    """The SHA-256 of a file of gigabytes, from the design's ranges."""
    h, zeros = hashlib.sha256(), bytes(1 << 20)
    for x in ranges:
        if x["kind"] == "zero":
            for left in range(x["length"], 0, -len(zeros)):
                h.update(zeros[:left])
        else:
            h.update(content.stream(seed, x["identity"], x["at"], x["length"], 2))
    return h.hexdigest()


def read(slug, mistakes, raw, broken=()):
    d = json.loads((CATALOG / "designs" / f"{slug}.json").read_text(encoding="utf-8"))
    known = [str(a["argv"][i + 1]) for a in d["steps"] for i, x in enumerate(a["argv"][:-1]) if x == "--identity"]
    r = Reader(raw, design_options(d), mistakes)
    r.keep = True
    got = r.all()
    as_ = ""
    if got.get("refused") and broken:                              # a break whose refusal is the point: what lies behind it, for the careless reader that the plan names
        r = Reader(raw, design_options(d), broken)
        r.keep, r.lax, as_ = True, True, f"refused ({got['refused']}); read with {' '.join(broken)}: "
        got = r.all()
    if got.get("refused"):
        return f"refused: {got['refused']}"
    n, own, empty, other = 0, 0, 0, []
    for p, o in sorted(got["tree"].items()):
        if o["type"] != "file":
            if o.get("error"):
                other.append(f"{p} {o['error']}")
            continue
        if o.get("error"):
            other.append(f"{p} {o['error']}")
        elif not o["size"]:
            empty += 1
        elif "bytes" not in o and (d.get("content") or {}).get(p) and hashed(d["content"][p], d["seed"]) == o["sha"]:
            own += 1
        elif "bytes" not in o:
            other.append(f"{p} too large to hold here, {o['size']} bytes")
        elif generated(o["bytes"], d["seed"], [p, *known]):
            n += 1
        elif (m := (d.get("content") or {}).get(p)) and mapped(o["bytes"], [{**x, "_seed": d["seed"]} for x in m]):
            own += 1
        else:
            other.append(f"{p} neither the generator's nor the design's")
    text = as_ + f"{n} files whole" + (f", {own} as the design says" if own else "") + (f", {empty} empty" if empty else "")
    return text + (f", {len(other)} other: " + "; ".join(other[:4]) + (" ..." if len(other) > 4 else "") if other else "")


def main():
    want = [a for a in sys.argv[1:] if a != "--write"]
    rows = list(csv.DictReader(TABLE.open(encoding="utf-8", newline=""), delimiter="\t", quoting=csv.QUOTE_NONE))
    plan = [x.split("\t")[:2] for x in (CATALOG / "fixture-plan.tsv").read_text(encoding="utf-8").splitlines()[1:]]
    lenient = {}
    for x in csv.DictReader((CATALOG / "siblings.tsv").open(encoding="utf-8", newline=""), delimiter="\t", quoting=csv.QUOTE_NONE):
        if x["sibling"] == "-":
            lenient.setdefault(x["image"], []).append(x["mistake"])
    broken = {x.split("\t")[1]: x.split("\t")[5].split() for x in (CATALOG / "fixture-plan.tsv").read_text(encoding="utf-8").splitlines()[1:] if x.split("-")[1] != "VAL" and x.split("\t")[1]}
    said, bad = {}, 0
    with tempfile.TemporaryDirectory(prefix="through-") as work:
        for r in rows:
            r.setdefault("read", "")
            if not r["why"].startswith(OURS):
                r["read"] = ""
                continue
            slugs = [s for c, s in plan if c == r["record"] and s not in ("", "-") and r["image"] in ("*", s)]
            if want and not set(want) & set(slugs):
                continue
            for s in slugs:
                if s in said:
                    continue
                if why := finished.why_not(s):
                    said[s], bad = f"not finished: {why}"[:80], bad + 1
                    print(f"{s}: {said[s]}")
                    continue
                raw = fl.unpack_image(fl.image_dir("fat") / f"{s}-img0.vhdx", Path(work) / "raw")
                try:
                    said[s] = read(s, lenient.get(s, []), raw, broken.get(s, ()))
                finally:
                    raw.unlink()
            text = " | ".join(f"{s}: {said[s]}" for s in slugs)
            if text != r["read"] and "--write" not in sys.argv:
                print(f"{r['record']}: {text}\n  the table: {r['read']}")
                bad += 1
            r["read"] = text
    if "--write" in sys.argv:
        TABLE.write_text("record\timage\twhy\tread\n" + "".join(f"{r['record']}\t{r['image']}\t{r['why']}\t{r['read'] or '-'}\n" for r in rows), encoding="utf-8", newline="\n")
    print(f"{len(said)} images read, {sum('other' in x or 'refused' in x for x in said.values())} with something that is not as written, {bad} problem(s)")
    return bad > 0


if __name__ == "__main__":
    sys.exit(main())
