#!/usr/bin/env python3
"""Anchor list from every layout/value table of libfsntfs' NTFS format description.

Usage: python spec-libfsntfs.py <src-root> <repo-root>
Writes <repo-root>/.corpus-work/ntfs/lists/on-disk/spec-libfsntfs.tsv
(item, group, value, key, ref, how, notes; key = item|group|value).
  field tables (Offset|Size): item = first line of the description, value = "offset:size" as written.
  value tables (Value|Identifier): item = identifier (else description), value = value.
  other tables: item = the column naming the row, value = the other key column.
Tables of document information, revision history, license and references are not layout and are left out.
Self-check: every row of every table fills exactly the declared column count, and the number of
tables seen equals the number of '|===' pairs. Exit non-zero on anything else. Python 3.9+, stdlib only.
"""
import re
import sys
from pathlib import Path

VERSION = "20260827"
DOC = "documentation/New Technologies File System (NTFS).asciidoc"
SKIP_FIRST = ("Characteristics", "Title", "Subject", "URL", "Author(s):", "Version")
SPAN = re.compile(r"(?:(?<=\s)|^)(\d+)\+$")


def die(msg):
    sys.exit("spec-libfsntfs: " + msg)


def clean(text):
    text = re.sub(r"\s\+(?=\n|$)", "", text)
    text = re.sub(r"\[\[\w+\]\]|\[yellow-background\]", "", text)
    text = re.sub(r"<<\w+,\s*([^>]+)>>", r"\1", text)
    return [l.strip().strip("*_").strip() for l in text.split("\n") if l.strip()]


def cells(body, first_line):
    """body = list of lines between the |=== markers; returns [(text, span, line)]."""
    text = "\n".join(body)
    parts = re.split(r"(?<!\\)\|", text)
    out, line = [], first_line
    line += parts[0].count("\n")
    span_m = SPAN.search(parts[0].rstrip())
    span = int(span_m.group(1)) if span_m else 1
    for part in parts[1:]:
        start = line
        line += part.count("\n")
        m = SPAN.search(part.rstrip())
        content = part.rstrip()[: m.start()] if m else part
        out.append((content, span, start))
        span = int(m.group(1)) if m else 1
    return out


def main():
    if len(sys.argv) != 3:
        die("usage: spec-libfsntfs.py <src-root> <repo-root>")
    path = Path(sys.argv[1]) / "libfsntfs" / VERSION / DOC
    if not path.is_file():
        die("missing " + str(path))
    lines = path.read_text(encoding="utf-8", errors="replace").split("\n")
    rows, seen, i, head, ncols, tables = [], {}, 0, "(front)", None, 0
    groups = {}
    while i < len(lines):
        line = lines[i]
        m = re.match(r"^(={1,6})\s+(\S.*)$", line)
        if m:
            head = re.sub(r"\[\[\w+\]\]", "", m.group(2)).strip()
        m = re.match(r'^\[cols="([^"]+)"', line)
        if m:
            ncols = len(m.group(1).split(","))
        if line.strip() == "|===":
            j = i + 1
            while j < len(lines) and lines[j].strip() != "|===":
                j += 1
            if j == len(lines):
                die("unterminated table at line %d" % (i + 1))
            if ncols is None:
                die("table without cols at line %d" % (i + 1))
            tables += 1
            table(cells(lines[i + 1:j], i + 2), ncols, head, i + 1, groups, rows)
            ncols, i = None, j
        i += 1
    pairs = sum(1 for l in lines if l.strip() == "|===")
    if pairs != 2 * tables:
        die("table count %d disagrees with %d markers" % (tables, pairs))
    out = []
    for item, group, value, ln, notes in rows:
        key = "%s|%s|%s" % (item, group, value)
        if key in seen:
            seen[key] += 1
            value = "%s#%d" % (value, seen[key])
            key = "%s|%s|%s" % (item, group, value)
        else:
            seen[key] = 1
        out.append("\t".join((item, group, value, key, "libfsntfs:%s:%d" % (DOC, ln), "text", notes)))
    if not out:
        die("no rows")
    dest = Path(sys.argv[2]) / ".corpus-work/ntfs/lists/on-disk/spec-libfsntfs.tsv"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text("item\tgroup\tvalue\tkey\tref\thow\tnotes\n" + "\n".join(out) + "\n", encoding="utf-8", newline="\n")
    print("spec-libfsntfs: %d rows from %d tables (%d groups)" % (len(out), tables, len(groups)))


def table(cs, ncols, head, start, groups, rows):
    grouped, row, width = [], [], 0
    for c in cs:
        row.append(c)
        width += c[1]
        if width > ncols:
            die("row overflows %d columns at line %d" % (ncols, c[2]))
        if width == ncols:
            grouped.append(row)
            row, width = [], 0
    if row:
        die("short last row in table at line %d" % start)
    header = [" ".join(clean(c[0])) for c in grouped[0]]
    if header[0] in SKIP_FIRST:
        return
    groups[head] = groups.get(head, 0) + 1
    group = head if groups[head] == 1 else "%s (%d)" % (head, groups[head])
    sub = ""
    for r in grouped[1:]:
        vals = [clean(c[0]) for c in r]
        ln = r[0][2]
        if len(r) == 1:
            sub = " ".join(vals[0])
            continue
        if len(r) != ncols:
            # a span inside a data row: keep it, padded
            vals += [[]] * (ncols - len(r))
        if not any(vals):
            continue  # spacer row
        flat = [" / ".join(v) for v in vals]
        desc = vals[-1]
        notes = []
        if header[:2] == ["Offset", "Size"]:
            item = desc[0] if desc else "(unnamed)"
            value = "%s:%s" % (flat[0], flat[1])
            if len(header) > 3 and flat[2]:
                notes.append("fixed value " + flat[2])
            notes += desc[1:]
        elif header[0] == "Value" and header[1] == "Identifier":
            item = flat[1] or (desc[0] if desc else "(unnamed)")
            value = flat[0]
            notes = desc if flat[1] else desc[1:]
        else:
            item = flat[1] if header[0] in ("MFT entry index", "Type", "Bit(s)") and ncols > 2 else flat[0]
            value = flat[0] if item != flat[0] else (flat[1] if ncols > 1 else "")
            item = item or "(unnamed)"
            notes = ["%s: %s" % (h, v) for h, v in zip(header[2:], flat[2:]) if v]
        if sub:
            notes.insert(0, "[%s]" % sub)
        clip = lambda s: re.sub(r"\s+", " ", s).strip()
        rows.append((clip(item), clip(group), clip(value), ln, clip("; ".join(notes))[:400]))


if __name__ == "__main__":
    main()
