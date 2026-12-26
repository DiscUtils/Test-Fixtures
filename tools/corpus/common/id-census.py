#!/usr/bin/env python3
"""Count every case and invariant ID mention in a catalog, and check a renumbering against the counts.

Independent of renumber.py: it shares no code with it, so it can catch renumber.py's mistakes.

  id-census.py count <catalog-dir> <out.tsv> [--prefixes-from <earlier census.tsv>]
      Writes one row per (file, line, ID) with the number of mentions: file, line, owner (the record ID for a .jsonl line,
      else -), id, count. IDs are normalised to PREFIX-<integer>, so EXT4-ACL-002 and EXT4-ACL-2 are one ID. The known
      prefixes come from the record IDs in every .jsonl file, plus (after a renumbering) those of the earlier census, so a
      prefix whose records were all deleted is still counted. An ID inside a path or file name is not counted.

  id-census.py check <before.tsv> <after.tsv> <id-map.tsv> [<renumber-report.txt>] [--details FILE]
      id-map rows: old, new, kind (renamed | successor | neutral | dangling). The expected count of each new ID, per file, is
      the sum of the before-counts of every old ID mapped to it (renamed or successor). Left out of "before": the lines of
      deleted records (kind successor or neutral) and rows the report says were dropped. neutral and dangling IDs must be
      gone. Every file and ID must match exactly, and so must the per-ID totals.

Prints one line. Exit 1 on any mismatch.
"""
import collections, json, re, sys
from pathlib import Path

TEXT = {".jsonl", ".tsv", ".md", ".json", ".txt"}


def norm(prefix, num):
    return f"{prefix}-{int(num):03d}"


def prefixes(catalog, extra=None):
    """Prefixes of every record ID in the catalog's .jsonl files, plus those of the IDs in an earlier census (extra)."""
    ps = set()
    for p in catalog.rglob("*.jsonl"):
        for line in p.read_text(encoding="utf-8").splitlines():
            if line.strip():
                try:
                    rid = json.loads(line).get("id", "")
                except ValueError:
                    continue
                m = re.match(r"(.+)-(\d+)$", rid if isinstance(rid, str) else "")
                if m:
                    ps.add(m.group(1))
    if extra:
        for row in load(extra):
            ps.add(row[3].rsplit("-", 1)[0])
    return ps


def count(catalog, out, prefixes_from=None):
    catalog = Path(catalog)
    ps = prefixes(catalog, prefixes_from)
    # An ID inside a path or file name (preceded by - / . _ or a letter or digit) is not a reference.
    rx = re.compile(r"(?<![A-Za-z0-9_./-])(" + "|".join(re.escape(p) for p in sorted(ps, key=len, reverse=True))
                    + r")-(\d+)\b")
    rows, total = [], 0
    for f in sorted(catalog.rglob("*")):
        if not f.is_file() or f.suffix not in TEXT or f.name == "renumbered.tsv":  # the history of old IDs, not references
            continue
        rel = f.relative_to(catalog).as_posix()
        for i, line in enumerate(f.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            c = collections.Counter(norm(m.group(1), m.group(2)) for m in rx.finditer(line))
            if not c:
                continue
            owner = "-"
            if f.suffix == ".jsonl":
                try:
                    rid = json.loads(line).get("id", "")
                    m = re.match(r"(.+)-(\d+)$", rid)
                    owner = norm(m.group(1), m.group(2)) if m else "-"
                except ValueError:
                    pass
            for k, v in c.items():
                rows.append(f"{rel}\t{i}\t{owner}\t{k}\t{v}")
                total += v
    Path(out).write_text("file\tline\towner\tid\tcount\n" + "\n".join(rows) + "\n", encoding="utf-8")
    print(f"census {catalog.name}: {total} mentions of {len({r.split(chr(9))[3] for r in rows})} IDs in "
          f"{len({r.split(chr(9))[0] for r in rows})} files")


def load(p):
    lines = Path(p).read_text(encoding="utf-8").splitlines()[1:]
    return [l.split("\t") for l in lines if l]


def normid(s):
    m = re.match(r"(.+)-(\d+)$", s)
    return norm(m.group(1), m.group(2)) if m else s


def check(before, after, idmap, report=None, details=None):
    mp = {}
    for l in Path(idmap).read_text(encoding="utf-8").splitlines():
        parts = l.split("\t")
        if len(parts) >= 3 and parts[0] != "old":
            mp[normid(parts[0])] = (normid(parts[1]) if parts[1] != "-" else None, parts[2])
    deleted = {o for o, (_, k) in mp.items() if k in ("successor", "neutral")}
    dropped = set()
    if report:
        for l in Path(report).read_text(encoding="utf-8").splitlines():
            m = re.match(r"REMOVED\t([^:\t]+):(\d+)\t.*\(row of", l)
            if m:
                dropped.add((Path(m.group(1)).as_posix(), m.group(2)))
    # A map.tsv row lists each ID once: a row naming a deleted record and its successor names the successor once afterwards.
    exp, exp_tot, unmapped, seen = collections.Counter(), collections.Counter(), set(), set()
    for f, line, owner, i, c in load(before):
        if owner in deleted or (f, line) in dropped or (Path(f).name, line) in dropped:
            continue
        if i not in mp:
            unmapped.add(i)
            continue
        new, kind = mp[i]
        if kind in ("renamed", "successor"):
            if Path(f).name == "map.tsv":
                if (f, line, new) in seen:
                    continue
                seen.add((f, line, new))
                c = 1
            exp[(f, new)] += int(c)
            exp_tot[new] += int(c)
    got, got_tot = collections.Counter(), collections.Counter()
    for f, line, owner, i, c in load(after):
        c = 1 if Path(f).name == "map.tsv" else c
        got[(f, i)] += int(c)
        got_tot[i] += int(c)
    bad = sorted(k for k in set(exp) | set(got) if exp[k] != got[k])
    bad_tot = sorted(k for k in set(exp_tot) | set(got_tot) if exp_tot[k] != got_tot[k])
    if details:
        with open(details, "w", encoding="utf-8") as d:
            for u in sorted(unmapped):
                d.write(f"UNMAPPED\t{u}\n")
            for f, i in bad:
                d.write(f"FILE\t{f}\t{i}\texpected {exp[(f, i)]}\tgot {got[(f, i)]}\n")
            for i in bad_tot:
                d.write(f"TOTAL\t{i}\texpected {exp_tot[i]}\tgot {got_tot[i]}\n")
    ok = not bad and not bad_tot and not unmapped
    print(f"check: {len(exp_tot)} IDs expected, {sum(exp_tot.values())} mentions; {len(bad_tot)} ID totals and "
          f"{len(bad)} file counts differ; {len(unmapped)} unmapped -> {'OK' if ok else 'FAIL'}")
    return 0 if ok else 1


if __name__ == "__main__":
    a = sys.argv[1:]
    det = pre = None
    if "--details" in a:
        k = a.index("--details")
        det = a[k + 1]
        del a[k:k + 2]
    if "--prefixes-from" in a:
        k = a.index("--prefixes-from")
        pre = a[k + 1]
        del a[k:k + 2]
    if a and a[0] == "count" and len(a) == 3:
        count(a[1], a[2], pre)
    elif a and a[0] == "check" and len(a) in (4, 5):
        sys.exit(check(*a[1:], details=det))
    else:
        print(__doc__)
        sys.exit(2)
