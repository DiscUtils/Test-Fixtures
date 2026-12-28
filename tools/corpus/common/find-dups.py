#!/usr/bin/env python3
"""Duplicate candidates (SI-066): pairs of records that may describe one scenario, for a settler to merge or keep apart.

Usage:
    python tools/corpus/common/find-dups.py catalog/<fs>/cases.jsonl [more.jsonl ...] [--text-ratio 0.80] [--pointer-overlap 0.5]
           [--all-areas] [--include-retired] [--decisions catalog/<fs>/dups-decided.tsv] [--done] [--new FILE] [--exhaustive]
           [--out FILE] [--verbose]

The text of a record is its `scenario` (cases) or `rule` (invariants); a record with no text gets no text signal. Two signals,
either one makes a candidate:
  text      the texts are similar: difflib ratio of the lower-cased texts >= --text-ratio, or the word sets (words of 3+ characters)
            share at least 70% of the smaller one (2 words or more)
  pointers  the `pointers` overlap: a file pointer (`[source:]path:line[-line][@tag]`) into the same path within 3 lines, or the
            same commit (a commit pointed to by 5 or more records does not count), shared at least twice and by at least
            --pointer-overlap of the record with fewer pointers
By default only pairs from different areas (`feature`, else `area`, else the ID without its number) are listed; --all-areas lists
pairs inside an area too. Retired records are left out unless --include-retired.
--decisions FILE (header `a<TAB>b<TAB>decision`, decision free text such as `keep-apart` or `merged into <ID>`): decided pairs, in
either order, are left out of the output; a file that does not exist yet holds no decisions, and the summary line says so. --done exits 1 while any candidate is undecided.
--new FILE (SI-095): only pairs with at least one record of FILE (a unit's output) against the files given and each other, for a
per-unit gate; a record of FILE replaces a record with its ID in the files.
Speed (SI-095): pairs of one area are skipped before scoring (unless --all-areas), and only candidate pairs are scored. The word test
is exact (prefix filtering on an inverted index); the text ratio is scored for pairs sharing half the smaller word set, or a rare
word (in at most max(25, n/20) records) up to a one-letter edit, or where either record has no rare word. That is not provably
lossless (a pair can reach the ratio while every rare word differs by more than one letter); --exhaustive scores every pair.
Output, tab separated with a header: id_a, id_b, signals, text_ratio, shared_pointers, text_a, text_b; strongest first; written to --out
(default .corpus-work/<fs>/dups.tsv when there are pairs; to stdout with --verbose and no --out). One summary line on stderr. Exit 0 (a candidate is a question, not an error) unless --done finds an undecided pair; 2 on bad input. Python 3.9+, stdlib.
"""
import argparse
import difflib
import json
import math
import re
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gitrel  # noqa: E402
from gitrel import parse_pointer  # noqa: E402


def text_of(rec):
    return str(rec.get("scenario") or rec.get("rule") or "").strip()


def pointer_keys(rec):
    lines, commits = set(), set()
    for p in rec.get("pointers") or []:
        ptr = parse_pointer(p if isinstance(p, str) else "")
        if ptr["kind"] == "commit":
            commits.add(ptr["sha"][:12])
        elif ptr["kind"] == "file":
            lines.add((ptr["path"], ptr["first"]))
    return lines, commits


def area(rec):
    return rec.get("feature") or rec.get("area") or re.sub(r"-\d+$", "", rec.get("id", ""))


def words(text):
    return {w for w in re.findall(r"[a-z0-9_]+", text.lower()) if len(w) >= 3}


CAND_SHARE = 0.5      # candidates share at least this part of the smaller word set (below the 0.7 of the word test)


def need(m, share):
    """the fewest shared words k with k / m >= share, as the float division decides it"""
    k = max(1, math.ceil(share * m) - 1)
    while k / m < share:
        k += 1
    return k


def word_ok(wx, wy):
    return bool(wx and wy) and min(len(wx), len(wy)) >= 2 and len(wx & wy) / min(len(wx), len(wy)) >= 0.7


def text_pairs(ids, info, a, new, decided):
    """(x, y) with x < y on the text signal; only candidates are scored (SI-095). A candidate pair shares at least CAND_SHARE of
    the smaller word set, found by prefix filtering: a record's rarest len-need+1 words hold a word of every record it shares need
    words with, so the word test (0.7) loses nothing. The text ratio is scored on the same candidates plus pairs sharing a rare
    word up to a one-letter edit and pairs where either record has no rare word: not provably lossless; --exhaustive scores
    every pair."""
    full, pre = defaultdict(list), defaultdict(list)
    for i in ids:
        for w in info[i][2]:
            full[w].append(i)
    df = {w: len(v) for w, v in full.items()}
    rare_max = max(25, len(ids) // 20)
    prefix, norare, rkeys, by_rkey = {}, set(), {}, defaultdict(list)
    for i in ids:
        ws = sorted(info[i][2], key=lambda w: (df[w], w))
        prefix[i] = ws[:len(ws) - need(len(ws), CAND_SHARE) + 1] if ws else []
        for w in prefix[i]:
            pre[w].append(i)
        if not ws or df[ws[0]] > rare_max:
            norare.add(i)
        rare = [w for w in ws if df[w] <= rare_max]   # a rare word, or it with one character left out (a one-letter edit)
        rkeys[i] = set(rare).union(*({w[:k] + w[k + 1:] for k in range(len(w))} for w in rare if len(w) >= 4))
        for k in rkeys[i]:
            by_rkey[k].append(i)
    rank = {i: n for n, i in enumerate(ids)}
    sm, sm2 = difflib.SequenceMatcher(autojunk=False), difflib.SequenceMatcher(autojunk=False)
    for x in ids if new is None else [i for i in ids if i in new]:
        wx = info[x][2]
        if a.exhaustive or x in norare:
            cands = ids
        else:
            cands = set(norare).union(*(by_rkey[k] for k in rkeys[x]), *(full[w] for w in prefix[x]),
                                      *(pre.get(w, ()) for w in wx))
        sm.set_seq2(info[x][1])
        for y in cands:
            if y == x or (rank[y] < rank[x] and (new is None or y in new)):
                continue                     # each pair once: from its first id, or from its first new id under --new
            lo, hi = (x, y) if rank[x] < rank[y] else (y, x)
            if (lo, hi) in decided or (not a.all_areas and area(info[x][0]) == area(info[y][0])):
                continue
            ok = word_ok(wx, info[y][2])
            if not ok:
                m = sm if lo == x else sm2
                if m is sm2:
                    sm2.set_seq2(info[lo][1])
                m.set_seq1(info[hi][1])
                ok = m.real_quick_ratio() >= a.text_ratio and m.quick_ratio() >= a.text_ratio and m.ratio() >= a.text_ratio
            if ok:
                yield lo, hi


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="+")
    ap.add_argument("--text-ratio", type=float, default=0.80)
    ap.add_argument("--pointer-overlap", type=float, default=0.5)
    ap.add_argument("--all-areas", action="store_true")
    ap.add_argument("--include-retired", action="store_true")
    ap.add_argument("--decisions")
    ap.add_argument("--done", action="store_true")
    ap.add_argument("--new")
    ap.add_argument("--exhaustive", action="store_true")
    ap.add_argument("--out")
    ap.add_argument("--verbose", action="store_true")
    a =ap.parse_args()
    recs, new = [], None
    for n, f in enumerate(a.files + ([a.new] if a.new else [])):
        try:
            got = [json.loads(l) for l in open(f, encoding="utf-8") if l.strip()]
        except (OSError, json.JSONDecodeError) as e:
            print(f"error: {f}: {e}", file=sys.stderr)
            return 2
        recs += got
        if n == len(a.files):
            new = {r["id"] for r in got if isinstance(r, dict) and r.get("id")}
    decided = set()
    no_file = bool(a.decisions) and not Path(a.decisions).exists()   # a new catalog: nothing decided yet
    if a.decisions and not no_file:
        try:
            lines = Path(a.decisions).read_text(encoding="utf-8").splitlines()
        except OSError as e:
            print(f"error: {e}", file=sys.stderr)
            return 2
        if not lines or lines[0].split("\t")[:3] != ["a", "b", "decision"]:
            print(f"error: {a.decisions}: header must be a<TAB>b<TAB>decision", file=sys.stderr)
            return 2
        for n, line in enumerate(lines[1:], 2):
            c = line.split("\t")
            if line.strip() and (len(c) < 3 or not c[2].strip()):
                print(f"error: {a.decisions}:{n}: needs a, b and a decision", file=sys.stderr)
                return 2
            if line.strip():
                decided.add(tuple(sorted((c[0].strip(), c[1].strip()))))
    recs = [r for r in recs if isinstance(r, dict) and r.get("id") and (a.include_retired or r.get("status") != "retired")]
    info = {r["id"]: (r, text_of(r).lower(), words(text_of(r)), *pointer_keys(r)) for r in recs}
    commit_use = defaultdict(int)
    for *_, cs in info.values():
        for c in cs:
            commit_use[c] += 1
    by_path, by_commit = defaultdict(list), defaultdict(list)
    for rid, (_r, _t, _w, ls, cs) in info.items():
        for p, n in ls:
            by_path[p].append((n, rid))
        for c in cs:
            if commit_use[c] < 5:
                by_commit[c].append(rid)
    shared = defaultdict(set)
    for p, lst in by_path.items():
        lst.sort()
        for i, (n1, r1) in enumerate(lst):
            for n2, r2 in lst[i + 1:]:
                if n2 - n1 > 3:
                    break
                if r1 != r2:
                    shared[tuple(sorted((r1, r2)))].add(f"{p}:{n1}")
    for c, ids in by_commit.items():
        for i, r1 in enumerate(ids):
            for r2 in ids[i + 1:]:
                if r1 != r2:
                    shared[tuple(sorted((r1, r2)))].add(c)
    rows = {}
    for (x, y), keys in shared.items():
        nx, ny = len(info[x][3]) + len(info[x][4]), len(info[y][3]) + len(info[y][4])
        if len(keys) >= 2 and len(keys) >= a.pointer_overlap * max(1, min(nx, ny)):
            rows[(x, y)] = {"pointers"}
    ids = sorted(i for i in info if info[i][1])
    for x, y in text_pairs(ids, info, a, new, decided):
        rows.setdefault((x, y), set()).add("text")
    out = []
    for (x, y), sig in rows.items():
        if (x, y) in decided or (not a.all_areas and area(info[x][0]) == area(info[y][0])):
            continue
        if new is not None and x not in new and y not in new:
            continue
        ratio = difflib.SequenceMatcher(None, info[x][1], info[y][1]).ratio()
        out.append((len(sig), len(shared.get((x, y), ())), ratio, x, y, "+".join(sorted(sig)), text_of(info[x][0]), text_of(info[y][0])))
    out.sort(key=lambda r: (-r[0], -r[1], -r[2], r[3], r[4]))
    table = "id_a\tid_b\tsignals\ttext_ratio\tshared_pointers\ttext_a\ttext_b\n" + "".join(
        f"{x}\t{y}\t{sig}\t{ratio:.2f}\t{n}\t{ta[:100]}\t{tb[:100]}\n" for _k, n, ratio, x, y, sig, ta, tb in out)
    where = ""
    if a.verbose and not a.out:
        print(table, end="")
    elif out or a.out:
        dest = Path(a.out) if a.out else gitrel.work_dir(Path(a.files[0]).resolve().parent) / "dups.tsv"
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(table, encoding="utf-8", newline="\n")
        where = f"; pairs in {dest}"
    print(f"{len(info)} record(s), {len(out)} undecided candidate pair(s) ({sum(1 for r in out if r[0] == 2)} on both signals), "
          f"{len(decided)} decided{f' (no file {a.decisions} yet)' if no_file else ''}{where}", file=sys.stderr)
    return 1 if a.done and out else 0


if __name__ == "__main__":
    sys.exit(main())
