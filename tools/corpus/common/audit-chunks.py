#!/usr/bin/env python3
"""Compare each auditor's chunks.tsv with its material (corpus-audit, a wave, step 2): who skimmed.

Usage, from the repository root:
    python tools/corpus/common/audit-chunks.py --fs <fs> --wave <n> [--max-chunk 400] [--unit-step audit/wave-<n>]

A source auditor passes when, for every slice, the line ranges logged in chunks.tsv cover all its lines (gaps up to 5 lines are
allowed) and no chunk is longer than --max-chunk lines. The brief asks for 250; the limit is higher, because a chunk that ends at the
end of a function is no skim. It is `thin` when more than --max-unopened of its chunks name no opened record (a full ID; what follows
the word `index` does not count): it read the index, not the records. A record auditor passes when every record has a line. A chunk line is
`<item><TAB><line range><TAB><what><TAB><IDs>`; the item is the slice key or the file's path, the range is `a-b` (also `lines a-b`,
several ranges with commas). Lines whose item or range cannot be read are counted, not guessed.
Writes <wave>/chunks-report.tsv (auditor, kind, lines, chunks, longest, uncovered, turns, verdict, what is missing) and prints one
line: how many passed, the auditors to resume, and those that have not finished (no examined.tsv yet). Exit 1 when any auditor is short, 2 on bad input. Python 3.9+, stdlib only.
"""
import argparse
import json
import re
import sys
from pathlib import Path

OPENED = re.compile(r"\b[A-Z][A-Z0-9]*(?:-[A-Z0-9]+)*-\d{2,}\b")
RANGE = re.compile(r"(\d+)\s*(?:-|\u2013|\.\.|to)\s*(\d+)")


def gaps(first, last, ranges, slack=5):
    """uncovered (a, b) line ranges of first..last longer than `slack` lines"""
    out, at = [], first
    for a, b in sorted(ranges):
        if a > at and min(a, last + 1) - at > slack:
            out.append((at, min(a - 1, last)))
        at = max(at, b + 1)
    if last - at + 1 > slack:
        out.append((at, last))
    return out


def turns_of(folder):
    try:
        return json.loads((folder / "run.json").read_text(encoding="utf-8")).get("turns") or 0
    except (OSError, ValueError):
        return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--fs", required=True)
    ap.add_argument("--wave", required=True, type=int)
    ap.add_argument("--max-chunk", type=int, default=400)
    ap.add_argument("--max-unopened", type=float, default=0.4, help="share of a source auditor's chunks that may name no opened record")
    ap.add_argument("--unit-step", help="driver step whose unit folders hold run.json (default: the auditor's folder)")
    a = ap.parse_args()
    work = Path(f".corpus-work/{a.fs}")
    wd = work / "audit" / f"wave-{a.wave}"
    try:
        wave = json.loads((wd / "wave.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        print(f"audit-chunks: {e}", file=sys.stderr)
        return 2
    rows, short, unfinished = [], [], []
    for au in (x for x in wave["auditors"] if x["kind"] != "noticed"):
        aid = au["auditor"]
        f = wd / aid / "chunks.tsv"
        lines = [l.split("\t") for l in f.read_text(encoding="utf-8-sig", errors="replace").splitlines() if l.strip()] if f.is_file() else []
        missing, unread, longest, total, n, closed = [], 0, 0, 0, 0, 0
        if au["kind"] == "source":
            slices = []
            for key in au["slices"]:
                tree, path, rng = key.split(":", 2)
                s, e = map(int, rng.split("-"))
                slices.append((key, tree, path, s, e, []))
                total += e - s + 1
            for c in lines:
                item = c[0].strip().strip("`").replace("\\", "/")
                got = [(int(x), int(y)) for x, y in RANGE.findall(c[1])] if len(c) > 1 else []
                hit = [x for x in slices if x[0] == item] or [x for x in slices if x[2] in item or (item and x[2].endswith(item.split(":")[-1]))]
                if not got or not hit:
                    unread += 1
                    continue
                n += 1
                closed += not OPENED.search(re.split("index", " ".join(c[3:]), flags=re.I)[0])
                for p, q in got:
                    longest = max(longest, q - p + 1)
                    for x in hit:             # several slices of one file: the range decides which
                        if q >= x[3] and p <= x[4]:
                            x[5].append((p, q))
            for key, _, _, s, e, r in slices:
                missing += [f"{key.rsplit(':', 1)[0]}:{p}-{q}" for p, q in gaps(s, e, r)]
        else:
            total = n = len(au["records"])
            text = "\n".join("\t".join(c) for c in lines)
            missing = [r for r in au["records"] if r not in text]
            n -= len(missing)
        done = (wd / aid / "examined.tsv").is_file()
        thin = n > 0 and closed / n > a.max_unopened
        bad = bool(missing) or longest > a.max_chunk or thin
        ufolder = work / a.unit_step / aid if a.unit_step else wd / aid
        if not a.unit_step and not (ufolder / "run.json").is_file():
            ufolder = work / "audit" / f"wave-{a.wave}" / aid   # where the driver's units of the skill's step are
        rows.append([aid, au["kind"], total, n, longest, len(missing), turns_of(ufolder), "unfinished" if not done else "thin" if thin and not missing else "short" if bad else "ok",
                     "; ".join(missing)[:1500] + (f" [{unread} unreadable line(s)]" if unread else "") + (f" [{closed} of {n} chunks with no opened record]" if closed else "") + ("" if done else " [no examined.tsv]")])
        if not done:
            unfinished.append(aid)
        elif bad:
            short.append(aid)
    (wd / "chunks-report.tsv").write_text("auditor\tkind\tmaterial\tchunks\tlongest\tuncovered\tturns\tverdict\tmissing\n" + "".join(
        "\t".join(map(str, r)) + "\n" for r in rows), encoding="utf-8", newline="\n")
    print(f"audit-chunks wave {a.wave}: {len(rows) - len(short) - len(unfinished)}/{len(rows)} auditors covered their material"
          + (f"; resume {' '.join(short)}" if short else "") + (f"; not finished {' '.join(unfinished)}" if unfinished else "") + f"; details in {wd / 'chunks-report.tsv'}")
    return 1 if short or unfinished else 0


if __name__ == "__main__":
    sys.exit(main())
