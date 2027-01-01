#!/usr/bin/env python3
"""Compare the `shows` texts of a set with the disk of their case: paths, file sizes, the image size, inode and cluster numbers that a text
names, against the view, the dump and the build log of the case's first image; rewrite what view and log settle.

Usage: python tools/corpus/common/shows-text.py <fs> [--root WORKTREE] [--write] [--out FILE]
  default   prints one line of counts; the rows go to FILE (default: <root>/.corpus-work/<fs>/shows-text.tsv) as TSV:
            source case image what text_says disk_has proposed   (`proposed` empty: for a person)
  --write   applies every row with `proposed` to its source and still writes the TSV
Exit 0; 2 when the set has no case with an image, or no view of any of its images.

Sources: `expected.shows` of cases.jsonl; the `shows` column of catalog/<fs>/case-shows.tsv; the `shows` of catalog/<fs>/designs/<slug>.json
(no part of the design's hash, stale.py DECIDES); and readers.tsv, which readers-table.py writes from the observations: its rows are only
reported (observe the disk again, then run readers-table.py).
What is looked at:
  path-moved  a path that the disk holds under one of the case's own folders (the manifest's `paths`): rewritten to the path on the disk
  path        a path that neither the view nor the build log has (reported)
  size        `<path> ... N bytes` or `N-byte <path>` where the view gives the path another size: rewritten to the view's
  image-size  `N MiB image|device|disk` that no `truncate -s` of the log has: rewritten to the log's size
  inode       `inode N` that is no object number of the view and no number of the dump; rewritten where the text names one path of the
              view and the view gives it an object number
  cluster     `cluster N` that the dump never prints (reported)
  fill        bytes a text says files are filled with, where the log writes the content generator's (reported)
"""
import argparse
import copy
import csv
import json
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fixturelib as fl  # noqa: E402
import settext as T  # noqa: E402

T_CUT = 290   # readers-table.py cuts a `shows` at 300 characters

BYTES_AFTER = r"(?P<path>{p})(?P<gap> \(| is | has size | has a size of | of size | with size | of )(?P<n>\d[\d,]*) bytes\b"   # its size, not what is read of it
BYTES_BEFORE = r"\b(?P<n>\d[\d,]*)-byte (?P<path>{p})(?![\w/])"


def check(s, case, slug, text):
    """[(what, says, has, proposed)] of one text of one case on its image; proposed is the whole new text or ''."""
    rows, view = [], s.view(slug)
    if view is None or not text:
        return rows
    paths, _ = view
    runs, _ = s.log_text(slug)
    own = [p for p in s.entry(slug, case).get("paths") or [] if p.startswith("/cases/")]
    new = text

    # paths
    moved, miss, several = [], [], []
    for p in T.stated_paths(text):
        if p in paths or p == "/" or len(paths) < 2 or p.startswith("/opt/") or (len(text) >= T_CUT and text.rstrip(". ").endswith(p)):
            continue   # a tool's own path; a word cut off at the end of a shortened text
        under = [o for o in own if o + p in paths]
        if len(under) == 1:
            moved.append(p)
            new = T.replace_path(new, p, under[0] + p)
        elif under:
            several.append(p)
        elif not re.search(r"(?<![\w])" + re.escape(p) + r"(?![\w.])", runs.replace("$MOUNT", " ")):
            miss.append(p)
    if moved:
        rows.append(("path-moved", " ".join(moved[:8]), " ".join(own[:3]) + "/...", "+"))
    if several:
        rows.append(("path-moved", " ".join(several[:8]), " ".join(own[:3]) + "/... (each)", ""))
    if miss:
        rows.append(("path", " ".join(miss[:8]), " ".join(own[:4]) or f"{len(paths)} paths", ""))

    # file sizes, on the text with the paths of the disk
    for pat in (BYTES_AFTER, BYTES_BEFORE):
        for m in list(re.finditer(pat.format(p=T.PATH.pattern), new))[::-1]:
            line = paths.get(m["path"].rstrip("."))
            said = int(m["n"].replace(",", ""))
            if line and isinstance(line.get("size"), int) and line.get("type") == "file" and line["size"] != said:
                rows.append(("size", f"{m['path']} {said} bytes", f"{line['size']} bytes", "+"))
                new = new[:m.start("n")] + str(line["size"]) + new[m.end("n"):]

    # the image size
    have = {T.size_of(n + u) for n, u in re.findall(r"truncate -s (\d+)([KMGTkmgt]?)\b", runs)}
    last = T.size_of(fl.log_configuration(s.build(slug) or {}).get("size")) if have else None
    for start, end, b, tok in reversed(T.stated_sizes(new)):
        if have and b not in have and b >= 1 << 20:
            rows.append(("image-size", tok, ", ".join(T.human(x) for x in sorted(have)), "+" if last else ""))
            if last:
                new = new[:start] + (T.human(last) if "B" in tok else fl.log_configuration(s.build(slug))["size"]) + new[end:]

    # fill bytes, where the log writes the content generator's
    if "content.py" in runs or "$CONTENT" in runs:
        f = sorted(set(re.findall(r"(?:[Ff]ill(?:ed|s|er)?(?: \w+){0,4} (?:with|by) |\ball (?:are |bytes )?|\bbytes are |\bfill(?:er|ed)? )(0x[0-9A-Fa-f]{2}\b|'[A-Z]')", new)))
        if f and not any(re.search(r"(?:fill|yes|tr |printf).*" + re.escape(x.strip("'")), runs) for x in f):
            rows.append(("fill", " ".join(f), "seeded content (content.py)", ""))

    # inode and cluster numbers
    dump = s.dump(slug)
    objects = {line.get("object") for line in paths.values() if line.get("object") is not None}
    numbers_in_dump = set(re.findall(r"\b\d+\b", dump))
    named = [p for p in T.stated_paths(new) if p in paths and paths[p].get("object") is not None]
    for m in list(re.finditer(r"\binode (?:number )?(\d+)\b", new))[::-1]:
        n = int(m[1])
        if n not in objects and m[1] not in numbers_in_dump and n < 1 << 40:   # a larger one is a value, not an object
            right = paths[named[0]]["object"] if len(named) == 1 else None
            rows.append(("inode", m[0], f"object {right} of {named[0]}" if right is not None else f"{len(objects)} object numbers", "+" if right is not None else ""))
            if right is not None:
                new = new[:m.start(1)] + str(right) + new[m.end(1):]
    if dump:
        for m in re.finditer(r"(?<!max )(?<!count )\bcluster (\d+)\b(?! clusters)", new):   # a cluster's number; `clusters N` is a count
            if m[1] not in numbers_in_dump:
                rows.append(("cluster", m[0], "not in the dump", ""))
    return [(w, a, b, new if c == "+" else "") for w, a, b, c in rows]


def first_image(s, case):
    return next((x for x in s.where.get(case, []) if s.build(x)), None)


def design_put(path, case, old, new):
    """Write a design's shows[case] = new, the rest of the file as it was. False where the text is not found as written."""
    text = path.read_text(encoding="utf-8")
    for ascii_ in (False, True):
        a, b = json.dumps(old, ensure_ascii=ascii_), json.dumps(new, ensure_ascii=ascii_)
        if text.count(a) == 1:
            fl.atomic_write_text(path, text.replace(a, b))
            return True
    return False


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("fs")
    ap.add_argument("--root", help="the worktree that holds catalog/<fs> and images/<fs> (default: this repository)")
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--out")
    a = ap.parse_args()
    try:
        s = T.Set(a.fs, a.root)
    except fl.Fatal as e:
        print(f"shows-text: {e}")
        return 2
    texts = []   # (source, case, image, text)
    for case, r in s.records.items():
        slug = first_image(s, case)
        if slug and isinstance((r.get("expected") or {}).get("shows"), str):
            texts.append(("cases.jsonl", case, slug, r["expected"]["shows"]))
    cs = s.folder / "case-shows.tsv"
    cs_rows = list(csv.DictReader(cs.open(encoding="utf-8"), delimiter="\t", quoting=csv.QUOTE_NONE)) if cs.is_file() else []
    for row in cs_rows:
        slug = first_image(s, row.get("case", ""))
        if slug and row.get("shows"):
            texts.append(("case-shows.tsv", row["case"], slug, row["shows"]))
    for slug in s.manifests:
        d = s.folder / "designs" / f"{slug}.json"
        if d.is_file() and s.build(slug):
            for case, text in (fl.load_json(d).get("shows") or {}).items():
                texts.append((f"designs/{slug}.json", case, slug, text))
    rd = s.folder / "readers.tsv"
    for row in csv.DictReader(rd.open(encoding="utf-8"), delimiter="\t", quoting=csv.QUOTE_NONE) if rd.is_file() else []:
        if row.get("shows") and row.get("image") in s.manifests and s.build(row["image"]):
            texts.append(("readers.tsv", row["case"], row["image"], row["shows"]))
    slugs = {t[2] for t in texts}
    if not texts or not any(s.view(x) is not None for x in slugs):
        print(f"shows-text {a.fs}: {len(texts)} texts on {len(slugs)} images with a view: nothing to compare (exit 2)")
        return 2
    rows = []
    for source, case, slug, text in texts:
        found = check(s, case, slug, text)
        final = next((p for *_, p in reversed(found) if p), "")
        for what, says, has, proposed in found:
            rows.append((source, case, slug, what, says, has, "" if source == "readers.tsv" else (final if proposed else "")))
    written = Counter()
    if a.write:
        new_of = {}
        for source, case, slug, what, says, has, proposed in rows:
            if proposed:
                new_of[source, case] = proposed
        changed = {}
        for (source, case), new in new_of.items():
            if source == "cases.jsonl":
                rec = changed.setdefault(case, copy.deepcopy(s.records[case]))
                rec["expected"]["shows"] = new
            elif source.startswith("designs/"):
                old = fl.load_json(s.folder / source)["shows"][case]
                written[source.split("/")[0]] += design_put(s.folder / source, case, old, new)
        if changed:
            written["cases.jsonl"] = T.write_records(s.folder, changed)
        if any(src == "case-shows.tsv" for src, _ in new_of):
            lines = cs.read_text(encoding="utf-8").split("\n")
            head = lines[0].split("\t")
            for i, line in enumerate(lines[1:], 1):
                cells = line.split("\t")
                if len(cells) == len(head) and ("case-shows.tsv", cells[head.index("case")]) in new_of:
                    cells[head.index("shows")] = T.tsv_cell(new_of["case-shows.tsv", cells[head.index("case")]], 10 ** 6)
                    lines[i] = "\t".join(cells)
                    written["case-shows.tsv"] += 1
            fl.atomic_write_text(cs, "\n".join(lines))
    out = Path(a.out) if a.out else s.root / ".corpus-work" / a.fs / "shows-text.tsv"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("source\tcase\timage\twhat\ttext_says\tdisk_has\tproposed\n"
                   + "".join("\t".join(T.tsv_cell(x, 2000 if i == 6 else 300) for i, x in enumerate(row)) + "\n" for row in rows), encoding="utf-8", newline="\n")
    settled = sum(1 for x in rows if x[6])
    print(f"shows-text {a.fs}: {len(texts)} texts, {len({(x[0], x[1]) for x in rows})} differ, {len(rows)} rows ({settled} settled, {len(rows) - settled} for a person) "
          f"{dict(sorted(Counter(x[3] for x in rows).items()))}; by source {dict(sorted(Counter(x[0].split('/')[0] for x in rows).items()))}; "
          + (f"written {dict(written)}" if a.write else "nothing written") + f"; rows in {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
