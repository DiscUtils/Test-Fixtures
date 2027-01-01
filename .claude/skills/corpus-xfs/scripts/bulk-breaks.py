#!/usr/bin/env python3
"""The images of many broken forms, each by script from its record: write the designs, try them, say from the proof what a wrong reader shows, build.

Usage (repository root, WSL as root, nice 19):
  python3 tools/corpus/phase2/batch.py -- python3 .claude/skills/corpus-xfs/scripts/bulk-breaks.py [-j N] [--try-only] CASE...
CASE is a broken case with a break file (breaks.md). All share the one VM of batch.py; -j is how many are on their way at a time. For each:
  1. make-breaks.py writes its design (before the first try, for all)
  2. try-design.py builds, observes and proves it in scratch (prove-break.py)
  3. an observed word that the record does not expect ends it here (`word differs`: the record or the image is wrong), as every other problem does
  4. `shows` is written from the proof, unless catalog/xfs/break-images has a text
  5. the real build, when the try was clean
A case is tried once; nothing is tried again. The proof lies in .corpus-work/xfs/tries/<slug>/proof.json, from where break-table.py takes it; a row for
each in .corpus-work/xfs/bulk.tsv (slug, outcome, kind, seconds of the try and of the build, why). Prints the breaks that were not built, and the counts."""
import argparse
import collections
import importlib.util
import json
import os
import re
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
HERE = Path(__file__).resolve().parent
CAT, WORK = ROOT / "catalog" / "xfs", ROOT / ".corpus-work" / "xfs"
BULK = WORK / "bulk.tsv"
PENDING = "pending: bulk-breaks.py writes this line from the proof of the try"
LOCK = threading.Lock()
RIGHT = {"refuses": "a refusal of the volume", "error-on-access": "an error when the object is read", "not-detected": "what Linux returns, which does not notice it",
         "read-only-only": "a mount that only reads", "reads-as-valid": "what Linux returns, which reports nothing", "warn-continue": "a warning, and what Linux returns", "crashes": "a refusal of the volume (Linux crashes)", "hangs": "an error (Linux does not end)"}


def words(w):
    return {str(x) for x in (w if isinstance(w, list) else [w])}


def table(path, key, row, head):
    """One row of a table, in place of the one that is there."""
    with LOCK:
        rows = dict(x.split("\t", 1) for x in path.read_text(encoding="utf-8").splitlines()[1:]) if path.is_file() else {}
        rows[key] = "\t".join(re.sub(r"\s+", " ", str(x)) for x in row)
        path.write_text(head + "\n" + "".join(f"{k}\t{v}\n" for k, v in sorted(rows.items())), encoding="utf-8", newline="\n")


WHO = {"none": "that checks nothing", "none, sizes by shifts": "that checks nothing and takes sizes from the superblock's shifts", "none, sizes by numbers": "that checks nothing and takes sizes from the superblock's numbers",
       "without the hash tables": "that checks nothing and takes names from the entries, without the hash table",
       "by the folder's size": "that checks nothing and reads a folder's blocks up to its size", "dots by their place": "that checks nothing and takes the first two entries of a folder for . and .. and every later one for a child",
       "by the tree's keys": "that checks nothing and searches an extent tree by its keys",
       "by the level in each block": "that checks nothing and takes the level of an extent tree's block from the block itself",
       "from leaf to leaf": "that checks nothing and goes from leaf to leaf of an extent tree", "a link by its block": "that checks nothing and takes as many bytes of a link's target as its block says",
       "by the inode tree": "that looks each inode up in the inode tree of its group", "type from the entry": "that takes a file's type from the folder's entry",
       "strict about types": "that refuses an entry's type that it does not know", "strict about features": "that refuses each feature bit that it does not know",
       "feature words of any version": "that uses version 5's feature words on version 4", "unwritten is zeros": "that takes an unwritten block of a folder for zeros",
       "the record's own": "that makes the mistake which the record names", "log none": "that does not read the log", "log stops": "that ends its replay at the damage and mounts",
       "log skips": "that leaves out the damaged part of the log and applies the rest"}
END = {"zeros": ", all zeros", "loop": ", without an end", "crash": "", "overrun": ""}
WHOM = {"sb.size": "A reader without this check that reads the header of every group"}   # a gate that not every reader passes


def clean(text):
    """Without bytes that no terminal shows and times (each build has its own), and with long names shortened."""
    text = re.sub(r"has the (\w+time) '(\d{4})-[^']*' for '(\d{4})-[^']*'", lambda m: f"has another {m[1]}" + (f", in the year {m[2]}" if m[2] != m[3] else ""), text)
    text = "".join(c if c.isprintable() else f"\\x{ord(c):02x}" for c in text)
    text = re.sub(r"(?:/: )?(?:\w*[Ee]rror: )?(?:bytearray index|index|unpack(?:_from)?) (?:out of range|requires a buffer of (?:at least )?\d+ bytes)(?: for unpacking \d+ bytes at offset \d+ \(actual buffer size is \d+\))?",
                  "it reads behind the end of the block or item", text).replace("ZeroDivisionError: integer division or modulo by zero", "it divides by zero")
    return re.sub(r"[^/\s]{60,}", lambda m: f"{m[0][:24]}...{m[0][-6:]}", text)


def says(proof, expected):
    """The design's `shows` line."""
    right = " or ".join(RIGHT.get(w, w) for w in sorted(words(expected.get("reader"))))
    check, text, more, reader, kind = "".join(proof["check"]), proof.get("text") or "", proof.get("paths") or 0, proof.get("reader"), proof["kind"]
    if reader == "log none":   # it differs on every volume with a dirty log: one that goes wrong at the damage says more
        got = {k: x for k, x in proof["readers"].items() if k in ("log stops", "log skips") and x["kind"] in ("other data", "zeros", "loop", "crash", "overrun") and not (x.get("text") or "").startswith("as ")}
        for k, x in list(got.items())[:1]:
            reader, text, more, kind = k, x["text"], x.get("paths") or 0, x["kind"]
        x = proof["readers"].get("check") or {}
        if not got and x.get("kind") == "gate":
            reader, text, more, kind = "check", x["text"], x.get("paths") or 0, "gate"
    text = clean(text)
    more = f" ({more} paths in all)" if more > 2 else ""
    if kind in END or kind == "other data":
        who = {"check": f"[without {check}] does not make this check", "structure": f"makes none of the checks of this structure ({check.split('.')[0]})"}.get(reader) or f"One {WHO[reader]}"
        return f"{who}: {text}{more}{END.get(kind, '')}; right is {right}"
    fails = not words(expected.get("reader")) <= {"reads-as-valid", "not-detected", "read-only-only", "warn-continue"}
    if kind == "ways differ":
        way = text if text.startswith("returns") else "shows: " + text
        linux = clean(proof["readers"][LINUX]["text"])
        if fails:
            return f"Linux meets it and gives an error; a reader that goes the same way without Linux's checks shows: {linux}. One {WHO[reader]} {way}{more}. Which way a reader goes is its choice; right is {right}, or the sound content"
        return f"Linux notices nothing and returns: {linux}. One {WHO[reader]} {way}{more}. Linux's answer is a choice, not the only right one"
    if kind == "undetected":
        return f"One that does not see it, where Linux does, shows: {text}{more}; right is {right}" if fails else f"Linux notices nothing, and a reader like it returns what the edit says: {text}{more}; right is {right}"
    if kind == "gate":
        if reader and reader not in ("check", "structure", "none") and not fails:
            return f"One {WHO[reader]}: {text}{more}; right is {right}"
        return f"{WHOM.get(check, 'A reader without this check')} ({check}) goes wrong a step later: {text}{more}; right is {right}"
    return f"Nothing differs in files or folders for any reader; right is {right}"


def script(name, *argv):
    r = subprocess.run(["nice", "-n", "19", "python3", str(HERE / name), *argv], cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
    return r.returncode, r.stdout


def damage(slug, refused):
    """Let the design say that a mount which replays the log ends badly; `named` puts the lines there in place of the blank."""
    f = CAT / "designs" / f"{slug}.json"
    d = json.loads(f.read_text(encoding="utf-8"))
    d["damage_after_replay"] = {"refused": refused, "lines": [" "], "reason": "The break: the replay refuses the log, so no mount but one without a replay opens the volume." if refused else
                                "The break is in the volume, and a replay leaves it."}
    f.write_text(json.dumps(d, indent=1, ensure_ascii=False), encoding="utf-8", newline="\n")


def named(slug):
    """The driver's lines at a refused replay, from the try's observation, without times, addresses and numbers."""
    f, seen = CAT / "designs" / f"{slug}.json", json.loads((WORK / "tries" / slug / "observation.json").read_text(encoding="utf-8"))
    d, lines = json.loads(f.read_text(encoding="utf-8")), []
    if (d.get("damage_after_replay") or {}).get("lines") != [" "] or not d["damage_after_replay"]["refused"]:
        return
    for x in (seen.get("kernel_log") or {}).get("replayed") or []:
        t = re.sub(r"^\[ *[\d.]+\] ", "", x)
        t = re.split(r"\+0x|\b0x|, (?:inode|xfs_)| at line| block ", re.sub(r"^XFS \([^)]*\): ", "", t))[0].strip()
        if t and t not in lines:
            lines.append(t)
    if lines:
        d["damage_after_replay"]["lines"] = lines
        f.write_text(json.dumps(d, indent=1, ensure_ascii=False), encoding="utf-8", newline="\n")


def one(name, try_only):
    x = json.loads(BREAKS[name].read_text(encoding="utf-8"))
    slug = SLUGS[name]
    start, outcome, proof, built = time.time(), "", {}, 0
    design = json.loads((CAT / "designs" / f"{slug}.json").read_text(encoding="utf-8"))
    dirty = any("crash" in s for s in design["steps"]) or any('"append"' in w for s in design["steps"] for w in s.get("argv", ()))
    if dirty and "refuses" in words(x["expected"].get("reader")) and "damage_after_replay" not in design:
        damage(slug, True)
    code, text = script("try-design.py", slug)
    if code and "named and not found" in text and (design.get("damage_after_replay") or {}).get("lines") in (None, [" "]):   # regen-fixture.py keeps the end of the message
        damage(slug, bool(re.search("refuses a read-write mount|log mount (finish )?failed", text)))
        code, text = script("try-design.py", slug)
    (WORK / "tries" / f"t-{slug}.txt").write_text(text, encoding="utf-8")
    tried = time.time() - start
    p = WORK / "tries" / slug / "proof.json"
    proof = json.loads(p.read_text(encoding="utf-8")) if p.is_file() else {"kind": "none", "check": [], "text": ""}
    why = ""
    if code:
        why = "; ".join(line for line in text.splitlines() if not re.match(r"XFS-|look:|images:|wrong-readers:|proof |try ", line))[:600]
        rest = [line for line in why.split("; ") if line]
        outcome = "word differs" if rest and all(x.startswith("nobody expects: ") and all(re.search(r"(reader|checker) word of", y) for y in x.split(" / ")) for x in rest) else "try not clean"
    else:
        outcome = "" if proof["kind"] in KINDS else "no proof"
    if not outcome:
        named(slug)
        d = CAT / "designs" / f"{slug}.json"
        design = json.loads(d.read_text(encoding="utf-8"))
        for c, line in design["shows"].items():
            if line == PENDING:   # a text by hand stays; the table has the proof beside it
                design["shows"][c] = says(proof, json.loads((WORK / "tries" / slug / "observation.json").read_text(encoding="utf-8"))["cases"].get(c) or x["expected"])
        d.write_text(json.dumps(design, indent=1, ensure_ascii=False), encoding="utf-8", newline="\n")
        outcome = "tried"
        if not try_only:
            start = time.time()
            code, text = script("try-design.py", "--final", slug)
            (WORK / "tries" / f"final-{slug}.log").write_text(text, encoding="utf-8")
            outcome, built = ("built", time.time() - start) if not code else ("build not clean", time.time() - start)
            why = "; ".join(text.strip().splitlines()[-3:])[:400] if code else ""
    table(BULK, slug, [outcome, proof["kind"], f"{tried:.0f}", f"{built:.0f}", why or "-"], "slug\toutcome\tkind\ttry\tbuild\twhy")
    if outcome not in ("built", "tried"):
        print(f"{slug}\t{outcome}\t{why[:300]}", flush=True)
    return outcome, proof["kind"], tried, built


LINUX = "Linux's way"
KINDS = ("other data", "zeros", "loop", "crash", "overrun", "undetected", "ways differ", "gate", "no harm", "unseen")
SLUGS, BREAKS = {}, {}   # by case: its image, its break file


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("-j", type=int, default=4)
    ap.add_argument("--try-only", action="store_true")
    ap.add_argument("breaks", nargs="+")
    a = ap.parse_args()
    os.environ["XFS_SLOTS"] = str(a.j)
    spec = importlib.util.spec_from_file_location("make_breaks", HERE / "make-breaks.py")
    mb = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mb)
    sys.argv = ["make-breaks.py", *a.breaks]
    mb.main()
    spec = importlib.util.spec_from_file_location("make_designs", HERE / "make-designs.py")
    md = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(md)
    BREAKS.update({c: md.break_file(c, CAT) for c in a.breaks})
    SLUGS.update({c: c.lower() for c in a.breaks if (CAT / "designs" / f"{c.lower()}.json").is_file()})
    start = time.time()
    (WORK / "tries").mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(a.j) as pool:
        got = list(pool.map(lambda b: one(b, a.try_only), [b for b in a.breaks if b in SLUGS]))
    took = time.time() - start
    print(f"bulk-breaks: {len(got)} in {took:.0f} s: " + ", ".join(f"{n} {k}" for k, n in collections.Counter(o for o, *_ in got).most_common())
          + "; " + ", ".join(f"{n} {k}" for k, n in collections.Counter(k for _, k, *_ in got).most_common()))
    return 0 if all(o in ("built", "tried") for o, *_ in got) else 1


if __name__ == "__main__":
    sys.exit(main())
