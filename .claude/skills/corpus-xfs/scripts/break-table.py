#!/usr/bin/env python3
"""The table that says which broken forms get an image, from the tries of bulk-breaks.py --try-only: catalog/xfs/break-table.tsv, a line for each live rule
and for the further breaks that may show something else.

Usage (repository root): python3 .claude/skills/corpus-xfs/scripts/break-table.py [--print KIND|VERDICT]
A line is for an edit on a base: `key` has a hash of the two, so that a line of an older edit or base is seen as old. Columns: break; key; base (`groups`, `own`,
`own + company`: make-breaks.py); what Linux does (reader and checker word as seen, and the record's where it differs; `mount only`: the volume opens
without a replay of its log); the check that refuses; then what each wrong reader of prove-break.py returns: without that check, without those of the
structure, without any, by another way to read (all that go wrong), with another way to take the log; `counts`, what a checker or a writer would count
otherwise; the break that shows the same; verdict; note; rule. "The same": the same check in the same way through the code, the same kind and the same
sort of answer. Whether anything is wrong at all is Linux's word, not the right reader's: it fails (error-on-access, refuses, hangs, crashes, or an object of the view
that cannot be read) or it reads.
Verdicts:
  final         Linux fails, and a wrong reader returns wrong data, zeros, or does not end well; or Linux reads right, and a wrong reader does not
  same          an earlier line shows the same mistake with the same sort of answer: one image is enough
  number only   all that is other is the size of the folder, file or link, the one that the edit wrote: weak
  too strict    Linux reads the volume; a normal reader refuses it or loses something: right is to read
  ways differ   a second normal way to read returns something else than the first: another choice than Linux's is as sound, and the image's text says so
  gate          no wrong data, but a reader without the check fails in another way or at another place: one image for each check
  type          right data for all, but the field is a version, a type or a feature that a reader cannot know
  retire        right data for all, also for a reader without any check, or nothing that a reader meets
  Linux too     Linux returns what the edit says and notices nothing, and so do all others: nothing tells right from wrong
  try again     no try, or no proof came of it: the reason stands in the note
The design of a break without an image is kept in .corpus-work/xfs/try-designs (make-breaks.py makes it again), so that the catalog has designs of images only.
catalog/xfs/break-decisions.tsv (break, verdict, why) overrides a verdict;
break-seconds.tsv (break, why) names the further breaks of a rule that get a line, below all first ones. Python 3.9+, standard library only."""
import argparse
import collections
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
CAT, WORK = ROOT / "catalog" / "xfs", ROOT / ".corpus-work" / "xfs"
HEAD = "break\tkey\tbase\tLinux\tcheck\twithout it\twithout the structure's\twithout any\tother ways\tlog\tcounts\tsame as\tverdict\tnote\trule"
WRONG = ("other data", "zeros", "loop", "crash", "overrun")
TYPE = re.compile(r"magic|version|incompat|ro_compat|feature|\.format$|\.type$|algo")


FAILS = re.compile(r"refuses|error-on-access|hangs|crashes|\S+ \(but an object fails\)")
CALLS = {"lstat", "read", "readdir", "readlink", "listxattr"}
HASHES = re.compile(r"dirleaf|danode|dir\.hash-order|dir\.block-leaf")   # the tables that only a lookup by name needs
LISTED = re.compile(r"listed and not found")


def only_size(x):
    return x.get("keys") == ["size"]


def rows(path):
    return [x.split("\t") for x in path.read_text(encoding="utf-8").splitlines()[1:]] if path.is_file() else []


def word(x):
    return "/".join(sorted({str(w.get("action") if isinstance(w, dict) else w) for w in (x if isinstance(x, list) else [x])}))


def linux(slug, case, expected):
    p = WORK / "tries" / slug / "observation.json"
    if not p.is_file():
        return "-"
    seen = json.loads(p.read_text(encoding="utf-8"))["cases"].get(case) or {}
    out = []
    for who in ("reader", "checker"):
        a, b = word(seen.get(who, "-")), word(expected.get(who))
        out.append(a if a == b else f"{a} (record: {b})")
    return ", ".join(out)


def shape(text):
    """An answer without its names and numbers: `X has the bytes of X`."""
    return re.sub(r"\S*/\S*|'[^']*'|\b0x[0-9a-f]+\b|\d+", "X", text.split(";")[0])


def base_of(design):
    text = json.dumps(design["steps"])
    return "groups" if "/decoy" in text else "log" if "/one-moved" in text and "/company" not in text else "own + company" if "/company" in text else "own"


def cell(r):
    return "-" if not r else r["kind"] if not r.get("text") else f"{r['kind']}: {r['text'].split(';')[0][:170]}" + (f" ({r['paths']})" if r.get("paths", 0) > 1 else "")


def judge(b, got, check, kind, seen, proof, places):
    """(verdict, what "the same" means here, note) of a proof."""
    fails, log = bool(FAILS.match(seen)), b.startswith("LOG-")
    if kind in ("none", "base fails"):
        return "try again", None, kind == "base fails" and f"the sound volume does not read: {proof['text']}"
    if seen == "-":
        return "try again", None, "no word of Linux"
    wrong = {k: x for k, x in got.items() if x["kind"] in WRONG and k != "Linux's way" and not k.startswith("log ")}
    sound = [k for k, x in got.items() if x["kind"] in ("no harm", "sound") and not k.startswith("log ")]
    area = check.split(".")[0]
    if kind == "ways differ" and not (log and fails):   # a log that Linux refuses, and the right reader replays: what it returns is wrong
        return "ways differ", ("ways", proof["reader"], got.get(proof["reader"], {}).get("kind"), re.sub("^INV-", "", b).split("-")[0]), ""
    if not fails:
        if "Linux's way" in got:   # the right reader does not agree with Linux: and none returns the sound volume
            return "Linux too", None, ""
        ways = {k: x for k, x in got.items() if k not in ("check", "structure", "none") and not k.startswith("log ")}
        for k, x in ways.items():
            if x["kind"] in WRONG and not only_size(x):
                return "final", (k, x["kind"], shape(x["text"])), ""
        if any(x["kind"] in WRONG for x in ways.values()):
            return "number only", None, ""
        for k, x in ways.items():
            if x["kind"] == "gate":
                return "too strict", (k, "strict", shape(x["text"])), ""
        return "retire", None, "Linux reads it, and so does every reader"
    beyond = {k: x for k, x in wrong.items() if not only_size(x)}
    stops = {k: x for k, x in got.items() if x["kind"] == "gate" and not k.startswith("log ")}
    if (beyond or stops) and "without the hash tables" in sound and (HASHES.match(check) or check == "-" and any(LISTED.search(x["text"] or "") for x in got.values())):
        x = next(iter((beyond or stops).values()))
        return "ways differ", ("table", check if check != "-" else "found", x["kind"], shape(x["text"])), "only a lookup by hash meets it"
    if beyond:
        k = next(iter(beyond))
        return "final", (check if k in ("check", "structure", "none") else f"{k}: {check}", beyond[k]["kind"], shape(beyond[k]["text"])) if check != "-" else None, ""
    if wrong:
        return "number only", None, ""
    if kind in ("undetected", "ways differ"):
        return "final", None, "the right reader lacks Linux's check: it is the wrong one"
    if log:   # `log none` differs on every volume with a dirty log
        for k in ("log stops", "log skips"):
            x = got.get(k) or {}
            if x.get("kind") in WRONG and not (x.get("text") or "").startswith("as "):
                return "final", (check if check != "-" else b, k, x["kind"]), "" if check != "-" else "the reason for Linux's failure is not among the right reader's checks"
    if any(k in sound for k in ("none", "structure", "check")) or not got:
        if TYPE.search(check):
            return "type", None, ""
        return "retire", None, "the right reader has no such check, so it is the careless one: it gets the right data" if check == "-" else "a reader without any check gets the right data"
    if any(x["kind"] == "gate" for x in got.values()):
        return "gate", ("gate", check if check != "-" else b, shape((got.get("none") or got.get("check") or {}).get("text") or "")), places.get(b) and f"tried elsewhere: {places[b]}"
    return "type" if TYPE.search(check) else "retire", None, "the reason for Linux's failure is not among the right reader's checks" if check == "-" else ""


def line_of(r, tried, places, decided, first, n="0"):
    case, b = r["id"], r["id"].replace("XFS-INV-", "") + "-" + n
    file = CAT / "breaks" / f"{case}-{n}.json"
    design = [p for folder in (WORK / "try-designs", CAT / "designs") for p in folder.glob(f"xfs-*-inv-{b.lower()}.json") if re.fullmatch(r"xfs-\w+-inv-" + b.lower(), p.stem)]   # INV-DIR-001 is not DIR-001
    design = [*{p.stem: p for p in design}.values()]   # the catalog's before the kept one of a try
    if len(design) > 1:
        raise SystemExit(f"{b}: two designs, one of an earlier base: {', '.join(p.stem for p in design)}")
    design = design[0] if design else None
    if not file.is_file() or not design:
        if b in decided:   # without a try
            return [b, *["-"] * 11, *decided[b][:2], r["rule"]]
        return [b, *["-"] * 11, "try again", "the catalog has no break file yet" if not file.is_file() else "make-breaks.py makes no design", r["rule"]]
    d, slug, expected = json.loads(design.read_text(encoding="utf-8")), design.stem, json.loads(file.read_text(encoding="utf-8"))["expected"]
    key = hashlib.sha256(json.dumps([d["configuration"], d["steps"]], sort_keys=True).encode()).hexdigest()[:8]
    p, t = WORK / "tries" / slug / "proof.json", tried.get(slug)
    proof = json.loads(p.read_text(encoding="utf-8")) if p.is_file() else {"kind": "none", "check": []}
    if proof.get("key", key) != key:
        proof, t = {"kind": "none", "check": []}, None
    got, check, kind = proof.get("readers", {}), ",".join(proof["check"]) or "-", proof["kind"]
    item = re.search(r"\ba (\w+) item", proof.get("refusal") or "")
    if check == "log.item" and item:   # each kind of item has its own code in Linux
        check += f" ({item[1]})"
    note = "" if t and t[1] in ("tried", "built") else f"{t[1]}: {t[5]}"[:300] if t else "not tried with this edit and base"
    seen = linux(slug, case, expected)
    view = WORK / "tries" / slug / "view.jsonl"
    if seen.startswith("refuses") and "refuses" not in d and (d.get("damage_after_replay") or {}).get("refused"):   # only the replay fails
        seen = seen.replace("refuses", "refuses (mount only)", 1)
    elif view.is_file() and any(CALLS & set(x.get("errors") or ()) for x in map(json.loads, view.read_text(encoding="utf-8").splitlines())):
        seen = re.sub(r"^(\S+?)(,?) ", r"\1 (but an object fails)\2 ", seen, count=1)   # the word of a rule of the whole volume is the mount's
    what, mark, more = judge(b, got, check, kind, seen, proof, places)
    note = "; ".join(filter(None, [more, note]))
    same = b
    if mark and b not in decided:
        same = first.setdefault(mark, b)
        if same != b:
            what = "same"
    if b in decided:
        what, note = decided[b][0], "; ".join(filter(None, [decided[b][1], note]))
    ways = {}
    for k, x in got.items():
        if k not in ("check", "structure", "none", "Linux's way") and not k.startswith("log ") and (x["kind"] in WRONG or x["kind"] == "sound"):
            ways.setdefault(cell(x), []).append(k.replace("none, ", ""))
    ways = [f"{'all other ways' if len(k) > 5 else ', '.join(k)}: {x}" for x, k in ways.items()]
    log = [f"{k[4:]}: {cell(x)}" for k, x in got.items() if k.startswith("log ")]
    lead = got.get("check") or got.get("Linux's way")
    return [b, key, base_of(d), seen, check, cell(lead), cell(got.get("structure")), cell(got.get("none")), " | ".join(ways) or "-", " | ".join(log) or "-", proof.get("counts") or "-",
            same if same != b else "-", what, note or "-", r["rule"]]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--print", dest="show")
    a = ap.parse_args()
    live = [r for r in map(json.loads, (CAT / "invariants.jsonl").read_text(encoding="utf-8").splitlines()) if r.get("status") != "retired"]
    tried = {r[0]: r for r in rows(WORK / "bulk.tsv")}
    places = {r[0]: r[1] for r in rows(CAT / "break-places.tsv")}
    decided = {r[0]: r[1:] for r in rows(CAT / "break-decisions.tsv")}
    first = {}
    log = lambda r: r["id"].startswith("XFS-INV-LOG-")  # noqa: E731
    made = {r["id"]: line_of(r, tried, places, decided, first) for r in sorted(live, key=log)}   # a mistake on the disk is shown there before a log carries it
    out = [made[r["id"]] for r in live]
    for b, why in rows(CAT / "break-seconds.tsv"):   # a further break of a rule, kept only where it shows what no first one does
        rule, n = b.rsplit("-", 1)
        out += [line_of(r, tried, places, decided, first, n) for r in live if r["id"] == "XFS-INV-" + rule]
    text = HEAD + "\n" + "".join("\t".join(re.sub(r"[\x00-\x1f\x7f]", lambda m: f"\\x{ord(m[0]):02x}", re.sub(r"\s+", " ", str(x)))[:600] for x in line) + "\n" for line in out)
    (CAT / "break-table.tsv").write_text(text, encoding="utf-8", newline="\n")
    at = {n: k for k, n in enumerate(HEAD.split("\t"))}
    for line in out:
        if a.show and (line[at["verdict"]] == a.show or any(line[at[c]].startswith(a.show) for c in ("without it", "without any"))):
            print("\t".join(line[:-1])[:700])
    print("verdicts: " + ", ".join(f"{n} {k}" for k, n in collections.Counter(x[at["verdict"]] for x in out).most_common()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
