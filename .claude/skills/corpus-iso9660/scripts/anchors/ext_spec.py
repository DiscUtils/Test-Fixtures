#!/usr/bin/env python
"""Field layout and "shall" rules of the extension documents: SUSP (IEEE P1281), RRIP (IEEE P1282) and El Torito.

Run:  python -I ext_spec.py [--src-root DIR] [--out-dir DIR]
Needs: stdlib; the text conversions (pdftotext -layout) at <src-root>/{susp/1.12,rrip/1.12,el-torito/1.0}/*.txt.
Writes on-disk/ext-layout.tsv and invariant/ext-rules.tsv, in the format of spec_layout.py.
Layout: the quoted `"BP a to BP b - Name"` items of SUSP and RRIP (BP is 1-based, written as a 0-based OFFSET:SIZE, or the BP
text itself when it is an expression) and the offset rows (hexadecimal) of El Torito figures 2 to 7. Rules: every `shall` sentence.
El Torito says "must", so its rules are the layout rows' text. Sentences are for local use; the documents are not redistributable.
Self-check: BP items against a plain count; the six El Torito tables each cover their 32 (figure 7: 2048) bytes without
a gap. Known faults of the document: figure 7 ends the pointer at 4A and starts the unused bytes there too. Exit 1 on a mismatch, 2 on a missing input.
"""
import argparse, os, re, sys
from pathlib import Path

HEAD = re.compile(r"^\s*(\d+(?:\.\d+)*)\.?\s+([A-Z\"].{2,90}?)\s*$")
ITEM = re.compile(r"^\s*\[[\w+]+\]\s+\"BP (.+?) ?(?:-(?: |$)|(?=Time Stamp))(.*)$")
FURNITURE = re.compile(r"unapproved IEEE Standards Draft|^IEEE P128\d, Draft")
FIGS = {2: "Validation entry", 3: "Initial/default entry", 4: "Section header entry", 5: "Section entry", 6: "Section entry extension",
        7: "Boot record volume descriptor"}
ROW = re.compile(r"^\s{0,3}([0-9A-F]{1,2})(?:-([0-9A-F]{1,3}))?\s+(\S.*)$")


def bp(text):
    m = re.fullmatch(r"(\d+)(?: to BP (\d+))?", text.strip())
    if not m:
        return "BP " + text.strip()
    a = int(m.group(1))
    return f"{a - 1}:{int(m.group(2) or a) - a + 1}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src-root")
    ap.add_argument("--out-dir", default=".corpus-work/iso9660/lists")
    a = ap.parse_args()
    root = Path(a.src_root or os.environ.get("CORPUS_SRC") or Path.home() / ".cache" / "corpus-src")
    layout, rules, bad = [], [], []
    for doc, ver in (("susp", "1.12"), ("rrip", "1.12"), ("el-torito", "1.0")):
        files = sorted((root / doc / ver).glob("*.txt"))
        if len(files) != 1:
            print(f"error: no single text under {root / doc / ver}", file=sys.stderr)
            sys.exit(2)
        L = files[0].read_text(encoding="utf-8", errors="replace").replace("\f", "").split("\n")
        ref = lambda i: f"{doc}:{files[0].name}:{i + 1}"
        if doc == "el-torito":
            start = next(i for i, s in enumerate(L) if s.startswith("Offset Type") or re.match(r"^\s*Offset\s+Type", s))
            rows = []
            for i in range(start, len(L)):
                m = re.match(r"^\s*Figure (\d+)\s*-", L[i])
                if m:
                    n = int(m.group(1))
                    at = 0
                    for lo, hi, text, j in rows:
                        if lo != at and not (n == 7 and lo == 0x4A):
                            bad.append(f"figure {n}: gap or overlap at {lo:X} (expected {at:X})")
                        at = hi + 1
                        layout.append((re.split(r"[.,]", text)[0][:80], f"el-torito figure {n} {FIGS[n]}", f"{lo}:{hi - lo + 1}", ref(j), "table", text[:300]))
                    if at != (2048 if n == 7 else 32):
                        bad.append(f"figure {n}: ends at {at:X}")
                    rows = []
                    if n == 7:
                        break
                    continue
                m = ROW.match(L[i])
                if m and not re.match(r"^\s{8,}", L[i]):
                    lo = int(m.group(1), 16)
                    # an enumeration line of a field (such as "0 No Emulation") is indented deeper than the offset column
                    if rows and lo <= rows[-1][0]:
                        continue
                    rows.append((lo, int(m.group(2) or m.group(1), 16), re.sub(r"\s+", " ", m.group(3)), i))
            continue
        body = next(i for i, s in enumerate(L) if re.match(r"^1\. PREFACE\s*$|^1\. [A-Z]+\s*$", s) and "...." not in s)
        sec = title = ""
        items = plain = seen = 0
        buf, begin, count = "", body, {}

        def flush():
            nonlocal buf, seen
            for s in re.split(r"(?<=[.;])\s+(?=[A-Z(\[])", buf.strip()):
                k = re.search(r"\bshall( not)?\b", s, re.I)
                if k:
                    seen += len(re.findall(r"\bshall\b", s, re.I))
                    count[sec] = count.get(sec, 0) + 1
                    rules.append((f"{doc} {sec}#{count[sec]}", f"{doc} {sec} {title}", k.group(0).lower(), ref(begin), "text", s[:600]))
            buf = ""
        for i in range(body, len(L)):
            s = L[i]
            if FURNITURE.search(s):
                continue
            plain += len(re.findall(r"\bshall\b", s, re.I))
            m = HEAD.match(s)
            if m and "...." not in s and not re.search(r"\bshall\b|[.;,]\s*$", s) and re.match(r"^\s{0,3}\d", s) and (m.group(1).count(".") or s.rstrip().isupper()):
                flush()
                sec, title = m.group(1), m.group(2).strip()
                continue
            m = ITEM.match(s)
            if m:
                flush()
                items += 1
                tail = m.group(2)
                if '"' not in tail:
                    tail += " " + L[i + 1].strip()
                layout.append((tail.split('"')[0].strip(), f"{doc} {sec} {title}", bp(m.group(1)), ref(i), "table", "BP " + m.group(1)))
            if not s.strip():
                if buf.rstrip().endswith((".", ";", ":")):
                    flush()
                continue
            if not buf:
                begin = i
            buf += s.strip() + " "
        flush()
        want = sum(1 for s in L[body:] if re.match(r"^\s*\[[\w+]+\]\s+\"BP ", s))
        if items != want:
            bad.append(f"{doc}: {items} items, {want} by plain count")
        if plain != seen:
            bad.append(f"{doc}: shall {seen} in sentences, {plain} in plain text")
    for rel, rows in (("on-disk/ext-layout.tsv", layout), ("invariant/ext-rules.tsv", rules)):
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
    print(f"layout={len(layout)} rules={len(rules)} mismatches={len(bad)}")
    if bad:
        print("\n".join(bad[:15]))
        sys.exit(1)


if __name__ == "__main__":
    main()
