#!/usr/bin/env python
"""Spec layout and spec rules of ECMA-119 (6th edition, with Annex C Joliet) from its text conversion.

Run:  python -I spec_layout.py [--src-root DIR] [--out-dir DIR] [--at-tag ecma-119=EDITION]
Needs: stdlib; <src-root>/ecma-119/<edition>/*.txt. Default out-dir .corpus-work/iso9660/lists (on-disk/, invariant/).
Why not spec-anchors.py: it reads `Name (N bytes): text` rows and capital SHALL; this standard has `BP` positions.
Layout: the table bodies are column-shuffled in the text, so rows come from the field clause headings `N.N.N Name (BP a to b)`,
which are clean; the date/time tables (RBP rows) are read from their tables; flag and permission bits and the Joliet CD-XA
label are a fixed list whose anchor line is verified. BP (1-based) is written as a 0-based OFFSET:SIZE.
Rules: every `shall` sentence of clauses 6-11, 14 and Annex C, except receiving-system behaviour.
Self-check: heading rows against the table-of-contents entries with BP; `shall` count in emitted plus skipped sentences
against the plain count over the same lines. Exit 1 on a mismatch, 2 on a missing input or anchor.
Written for the 6th edition; other editions may fail the anchors.
"""
import argparse, os, re, sys
from pathlib import Path

HEADBP = re.compile(r"^(\d+(?:\.\d+)+)\s+(.+?)\s*([\(\[])\s*((?:R?BP)\b.*?)[\)\]]\s*$")
HEAD = re.compile(r"^((?:C\.)?\d+(?:\.\d+)*|C\.\d+(?:\.\d+)*)\s+([A-Z].{1,110}?)\s*$")
FURNITURE = re.compile(r"Ecma International")
# expression positions: BP text (spaces removed) -> 0-based OFFSET:SIZE
EXPR = {
    "34to(33+LEN_FI)": "33:LEN_FI", "(34+LEN_FI)": "33+LEN_FI:1",
    "(LEN_DR-LEN_SU+1)toLEN_DR": "LEN_DR-LEN_SU:LEN_SU", "9to(8+LEN_DI)": "8:LEN_DI", "(9+LEN_DI)": "8+LEN_DI:1",
    "251to(250+LEN_AU)": "250:LEN_AU", "(251+LEN_AU)to(250+LEN_ESC+LEN_AU)": "250+LEN_AU:LEN_ESC",
}


def die(msg):
    print("error: " + msg, file=sys.stderr)
    sys.exit(2)


def value(bp):
    s = re.sub(r"\s+", "", bp.replace("BP", "", 1))
    s = re.sub(r"(\d) (\d)", r"\1\2", s)
    if s in EXPR:
        return EXPR[s]
    m = re.fullmatch(r"(\d+)(?:to(\d+))?", s)
    if not m:
        die("unknown byte position: " + bp)
    a = int(m.group(1))
    return f"{a - 1}:{int(m.group(2) or a) - a + 1}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src-root")
    ap.add_argument("--out-dir", default=".corpus-work/iso9660/lists")
    ap.add_argument("--at-tag", default="ecma-119=6th-edition")
    a = ap.parse_args()
    ed = a.at_tag.split("=", 1)[1]
    root = Path(a.src_root or os.environ.get("CORPUS_SRC") or Path.home() / ".cache" / "corpus-src")
    files = sorted((root / "ecma-119" / ed).glob("*.txt"))
    if len(files) != 1:
        die(f"no single text under {root / 'ecma-119' / ed}")
    name = files[0].name
    L = files[0].read_text(encoding="utf-8", errors="replace").replace("\f", "").split("\n")
    ref = lambda i: f"ecma-119:{name}:{i + 1}"

    def find(rx, after=0):
        for i in range(after, len(L)):
            if re.search(rx, L[i]):
                return i
        die("anchor not found: " + rx)

    body = find(r"^6\s+Requirements for a medium\s*$")
    titles = {}
    for i in range(body, len(L)):
        m = HEAD.match(L[i])
        if m and "...." not in L[i]:
            titles.setdefault(m.group(1), m.group(2))
    layout = []
    nhead = 0
    for i in range(body, len(L)):
        m = HEADBP.match(L[i].replace("LEN_ ", "LEN_"))
        if not m or "...." in L[i]:
            continue
        sec, field, bp = m.group(1), m.group(2), m.group(4)
        parent = sec.rsplit(".", 1)[0]
        nhead += 1
        layout.append((field, f"{parent} {titles[parent]}", value(bp), ref(i), "table", f"clause {sec}; {bp}"))
    toc = sum(1 for i in range(body) if re.match(r"^\d+(\.\d+)+\s.*[\(\[]\s*R?BP\b", L[i]))
    bad = [] if toc == nhead else [f"headings with BP: {nhead} in body, {toc} in contents"]
    # SVD/EVD fields that have no clause of their own: same as the primary descriptor (9.5.1, Table 6)
    have = {r[2] for r in layout if r[1].startswith("9.5 ")}
    for r in [x for x in layout if x[1].startswith("9.4 ")]:
        if r[2] not in have and r[2] != "7:1":
            layout.append((r[0], f"9.5 {titles['9.5']}", r[2], r[3], "table",
                           r[5] + "; same as the primary volume descriptor (9.5.1, Table 6)"))
    # date and time tables
    for cap, sec, rows in (("Table 5 -- Date and time format", "9.4.27.2 Date and time format", 8),
                           ("Table 9 -- Recording date and time", "10.1.6 Recording date and time", 7)):
        start = find(re.escape(cap))
        got = {}
        for i in range(start + 1, start + 30):
            m = re.match(r"^\s*(\d+)(?: to (\d+))?\s{2,}(\S.*?)(?:\s{2,}.*)?$", L[i])
            if m and "Ecma" not in L[i] and int(m.group(1)) not in got:
                text = m.group(3)
                if text.startswith("in number of"):
                    text = "Offset from Greenwich Mean Time (15 min intervals)"
                text = re.sub(r"\s+(Digits|Numerical value)$", "", text)
                lo, hi = int(m.group(1)), int(m.group(2) or m.group(1))
                got[lo] = (text, sec, f"{lo - 1}:{hi - lo + 1}", ref(i), "table", f"RBP {lo} to {hi} of the date field")
        if len(got) != rows:
            bad.append(f"{cap}: {len(got)} rows, expected {rows}")
        layout += [got[k] for k in sorted(got)]
    # bit fields (position = bit number; anchor line verified)
    fl = find(r"Table 10 -- File flags\s*$")
    for bit, n, nm in ((0, 1, "Existence"), (1, 1, "Directory"), (2, 1, "Associated file"), (3, 1, "Record"),
                       (4, 1, "Protection"), (5, 2, "Reserved"), (7, 1, "Multi-extent")):
        i = find(r"^\s*(\d+( to \d+)?\s+)?" + nm, fl + 1)
        layout.append((nm, "10.1.7 File flags", f"b{bit}:{n}", ref(i), "table", "bit of the file flags byte (offset 25)"))
    i = find(r"^9\.5\.4 Volume flags")
    i = find(r"^Bit 0:", i)
    layout.append(("Unregistered escape sequences", "9.5.4 Volume flags", "b0:1", ref(i), "table", "bit of byte offset 7"))
    layout.append(("Reserved", "9.5.4 Volume flags", "b1:7", ref(find(r"^Bits 1 to 7", i)), "table", "bit of byte offset 7"))
    i = find(r"Table 13 -- Permissions\s*$")
    who = ("system", "owner", "group", "other")
    for bit in range(16):
        nm = "Reserved (set to ONE)" if bit % 2 else f"{who[bit // 4]} may not {'execute' if bit % 4 else 'read'}"
        layout.append((f"{nm} [bit {bit}]", "10.5.4 Permissions", f"b{bit}:1", ref(i), "table",
                       "bit of the 16-bit permissions field (EAR offset 8..9); bit 0 = LSB of the byte at offset 9"))
    i = find(r"CD-ROM XA Label shall be located at offset 1024")
    layout.append(("CD-XA001 label", "C.5.2 CD-XA Extensions to Joliet", "1024:8", ref(i), "table",
                   "in the Joliet supplementary volume descriptor; 0-based offset 1024 (BP 1025)"))

    # rules
    ranges = [(body, find(r"^12\s+[A-Z]", body)), (find(r"^14\s+Requirements for an originating", body),
              find(r"^15\s+Requirements for a receiving", body))]
    annex = find(r"^\s+Annex C\s*$", body)
    ranges.append((annex, find(r"^C\.6 Bibliography", annex)))
    rules, plain, seen_shall = [], 0, 0
    count = {}
    for lo, hi in ranges:
        sec, buf, start = "(front)", "", lo

        def flush():
            nonlocal buf, seen_shall
            for snt in re.split(r"(?<=[.;])\s+(?=[A-Z(\-]|1 shall)", buf.strip()):
                k = re.search(r"\bshall( not)?\b", snt)
                if not k:
                    continue
                seen_shall += len(re.findall(r"\bshall\b", snt))
                if re.search(r"receiving systems? shall|terminology used shall", snt):
                    continue
                count[sec] = count.get(sec, 0) + 1
                rules.append((f"{sec}#{count[sec]}", f"{sec} {titles.get(sec, '')}".strip(), k.group(0), ref(start), "text",
                              snt[:600]))
            buf = ""
        for i in range(lo, hi):
            s = L[i].strip()
            if FURNITURE.search(s):
                continue
            plain += len(re.findall(r"\bshall\b", s))
            h = HEAD.match(L[i])
            if h and "...." not in s and not s.endswith((".", ";")) and (lo != annex or h.group(1).startswith("C.")):
                flush()
                sec = h.group(1)
                titles.setdefault(sec, h.group(2))
                continue
            if not s:
                if buf.rstrip().endswith((".", ";", ":")):
                    flush()
                continue
            if s.startswith("--"):
                flush()
            if not buf:
                start = i
            buf += s + " "
        flush()
    if plain != seen_shall:
        bad.append(f"shall: {seen_shall} in sentences, {plain} in plain text")

    for rel, rows in (("on-disk/spec-layout.tsv", layout), ("invariant/spec-rules.tsv", rules)):
        lines, keys = ["item\tgroup\tvalue\tkey\tref\thow\tnotes"], set()
        for r in rows:
            key = "|".join(r[:3])
            if key in keys:
                bad.append("duplicate key " + key)
            keys.add(key)
            lines.append("\t".join(x.replace("\t", " ") for x in r[:3] + (key,) + r[3:]))
        p = Path(a.out_dir) / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print(f"layout={len(layout)} (headings {nhead}, contents {toc}) rules={len(rules)} shall={seen_shall}/{plain} mismatches={len(bad)}")
    if bad:
        print("\n".join(bad[:15]))
        sys.exit(1)


if __name__ == "__main__":
    main()
