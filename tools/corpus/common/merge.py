#!/usr/bin/env python3
"""Merge finished units' out.jsonl into a catalog file, under a lock, resumably.

Usage, from the repository root:
    python tools/corpus/common/merge.py --fs <fs> --into catalog/<fs>/cases.jsonl UNIT_DIR [UNIT_DIR ...] [--work .corpus-work/<fs>]
           [--step S]

UNIT_DIR is a unit folder (.corpus-work/<fs>/<step>/<unit>), merged in the order given: a later unit's version of a record replaces an
earlier one, so give produce units before their settle, fix and dispute units. For each unit:
  - a unit with a MERGED file is skipped (a rerun merges only what is not in yet);
  - its out.jsonl must hold the number of records its log.md states in its last `RECORDS <n>` (anywhere in a line), else the merge
    stops; a log with no such count is merged with a warning;
  - each record is added, or replaces the record with its ID; for a unit with a fix-list.txt (fix and settle units, whose out.jsonl
    is the whole file as given), only the records it lists and records new to the file, so a merge that landed since it was given
    is kept.
Every `ref:<area>/<description>` placeholder that an xref unit resolved (<work>/xref/*/resolved.tsv, `<placeholder><TAB><ID>`) is
replaced by its ID, in the merged and in the existing records. The file is written sorted by ID through a temporary file and a
replace (retried while another process holds it open), then each unit gets its MERGED file, then `relink-retired.py` (links to
records the merge retired move to their `moved_to`) and `lint-catalog.py --fix-symmetric` run on the file. Refused while another merge holds <work>/merge.lock, or (when the queue exists) while `driver.py merge-ready
--step S` reports an open unit of the step or an open xref unit; S is --step, else the step folder of each UNIT_DIR, and a UNIT_DIR
outside <work>/<step>/ needs --step (SI-095). Exit: lint's exit code once merged; 1 when refused or a count disagrees; 2 on bad input. Python 3.9+, stdlib only.
"""
import argparse
import json
import os
import subprocess
import re
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent


def fail(msg, code=1):
    print(f"merge.py: {msg}", file=sys.stderr)
    sys.exit(code)


def read_jsonl(path):
    try:
        return [json.loads(l) for l in Path(path).read_text(encoding="utf-8").splitlines() if l.strip()]
    except (OSError, json.JSONDecodeError) as e:
        fail(f"{path}: {e}", 2)


def step_of(unit, work):
    """the step of a unit folder <work>/<step>/<unit>, or None"""
    try:
        rel = Path(unit).resolve().relative_to(work.resolve()).parts
    except ValueError:
        return None
    return rel[0] if len(rel) == 2 else None


def replace_refs(value, table):
    if isinstance(value, str):
        return table.get(value, value)
    if isinstance(value, list):
        return [replace_refs(v, table) for v in value]
    if isinstance(value, dict):
        return {k: replace_refs(v, table) for k, v in value.items()}
    return value


def note_held(rec, held):
    """the record with each held placeholder (driver.py: its area has no IDs yet) taken out of its lists and named in `notes`"""
    found = []

    def strip(v):
        if isinstance(v, list):
            out = []
            for x in v:   # an element is the placeholder, or an object that links to it ({"case": "ref:..."})
                hit = [y for y in (x.values() if isinstance(x, dict) else [x]) if isinstance(y, str) and y in held]
                found.extend(hit)
                out += [] if hit else [strip(x)]
            return out
        return {k: strip(x) for k, x in v.items()} if isinstance(v, dict) else v

    new = strip(rec) if held else rec
    if not found:
        return rec
    notes = [str(new.get("notes") or "").strip()] + [f"(cross-area {r[4:].split('/', 1)[0]}: {r.split('/', 1)[1]})" for r in dict.fromkeys(found)]
    return {**new, "notes": " ".join(n for n in notes if n)}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--fs", required=True)
    ap.add_argument("--into", required=True)
    ap.add_argument("--work")
    ap.add_argument("--step")
    ap.add_argument("units", nargs="+")
    a = ap.parse_args()
    work = Path(a.work or f".corpus-work/{a.fs}")
    if (work / "driver" / "state.json").is_file():
        steps = [a.step] if a.step else sorted({step_of(u, work) for u in a.units})
        if None in steps:
            fail("give --step: a unit folder is not <work>/<step>/<unit>", 2)
        for step in steps:
            p = subprocess.run([sys.executable, str(HERE / "driver.py"), "--work", str(work), "merge-ready", "--step", step],
                               capture_output=True, text=True)
            if p.returncode:
                fail(p.stderr.strip())
    lock = work / "merge.lock"
    work.mkdir(parents=True, exist_ok=True)
    try:
        os.close(os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
    except FileExistsError:
        fail(f"{lock} exists: another merge is running (delete it if none is)")
    try:
        into = Path(a.into)
        recs = {r["id"]: r for r in (read_jsonl(into) if into.is_file() else [])}
        done = []
        for u in map(Path, a.units):
            if (u / "MERGED").is_file():
                print(f"{u}: already merged, skipped", file=sys.stderr)
                continue
            out = read_jsonl(u / "out.jsonl")
            log = (u / "log.md").read_text(encoding="utf-8").splitlines() if (u / "log.md").is_file() else []
            counts = [m for l in log for m in re.findall(r"\bRECORDS\s+(\d+)\b", l)]   # also when a unit put it mid-line
            if not counts:                         # the unit finished (DONE); a missing count line alone does not stop the merge
                print(f"{u}: log.md has no `RECORDS <n>` line; merging its {len(out)} record(s) unchecked", file=sys.stderr)
            elif int(counts[-1]) != len(out):
                fail(f"{u}: out.jsonl holds {len(out)} record(s), log.md says {counts[-1]}")
            scope = None
            if (u / "fix-list.txt").is_file():      # a fix or settle unit: its out.jsonl is the whole file as given
                scope = {l.strip() for l in (u / "fix-list.txt").read_text(encoding="utf-8-sig").splitlines() if l.strip()}
            for r in out:
                if not isinstance(r, dict) or not r.get("id"):
                    fail(f"{u}/out.jsonl: a record without id", 2)
                if scope is not None and r["id"] not in scope and r["id"] in recs:
                    continue                        # outside the fix list: keep the catalog's version (a later merge may have changed it)
                recs[r["id"]] = r
            done.append((u, len(out)))
        table = {}
        for res in sorted((work / "xref").glob("*/resolved.tsv")):
            for line in res.read_text(encoding="utf-8").splitlines():
                ref, _, rid = line.partition("\t")
                if ref.startswith("ref:") and rid.strip():
                    table[ref.strip()] = rid.strip()
        held_file = work / "xref-held.tsv"
        held = {l.split("\t")[0] for l in held_file.read_text(encoding="utf-8").splitlines() if l.strip()} - set(table) if held_file.is_file() else set()
        recs = {k: note_held(replace_refs(v, table), held) for k, v in recs.items()}
        tmp = into.with_name(into.name + ".tmp")
        tmp.write_text("".join(json.dumps(recs[k], ensure_ascii=False) + "\n" for k in sorted(recs)), encoding="utf-8", newline="\n")
        for i in range(50):
            try:
                os.replace(tmp, into)
                break
            except PermissionError:
                time.sleep(0.2)
        else:
            fail(f"cannot replace {into}: still open in another process")
        for u, n in done:
            (u / "MERGED").write_text(f"{n} record(s) into {into}\n", encoding="utf-8")
        print(f"merged {sum(n for _, n in done)} record(s) from {len(done)} unit(s) into {into} ({len(recs)} records); "
              f"{len(table)} placeholder(s) resolved", file=sys.stderr)
        rl = subprocess.run([sys.executable, str(HERE / "relink-retired.py"), str(into)], capture_output=True, text=True)
        print(rl.stdout.strip() or rl.stderr.strip(), file=sys.stderr)
        if rl.returncode:
            return rl.returncode
    finally:
        lock.unlink(missing_ok=True)
    return subprocess.run([sys.executable, str(HERE / "lint-catalog.py"), str(into), "--fix-symmetric"]).returncode


if __name__ == "__main__":
    sys.exit(main())
