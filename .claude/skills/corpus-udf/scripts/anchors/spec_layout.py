#!/usr/bin/env python3
"""Spec layout and spec rules lists for UDF (ECMA-167 + OSTA UDF 1.02..2.60) from the text conversions.

Run: python -I spec_layout.py [--src-root DIR] [--out-dir DIR]     (src-root default $CORPUS_SRC or ~/.cache/corpus-src)
Needs: stdlib only; texts <src-root>/ecma-167/{3rd,2nd}-edition/*.txt and <src-root>/osta-udf/<rev>/udf<rev>.txt.
Writes <out-dir>/on-disk/spec-layout.tsv and <out-dir>/invariant/spec-rules.tsv
(item group value key ref how notes). Exit 1 on self-check mismatch, 2 on a missing input.

Why not spec-anchors.py: it reads `Name (N bytes): text` rows and capitalised MUST/SHALL; these texts have tables
`BP Length Name Contents` with `offset length name contents` rows and lower-case `shall`. This script is its own parser
for that shape (same output columns, how = `table` / `text`).

layout: one row per table row; item=field, group=`<doc> <section> <structure>`, value=`BP:length` as printed (length may be
an expression, e.g. 8*RT_L). ECMA tables of parts 2-4 (parts 3 and 4 are the asked ones). OSTA 1.02 in full; later
revisions only tables absent or different (field, BP, length) from the previous revision (same structure title).
Offset check: a row whose BP != previous BP + previous length is noted `OFFSET-CHECK` (reported, not fixed).
rules: sentences with shall/should/may/only/always/never/must and numeric-limit words from ECMA-167 3rd parts 3-4 and
OSTA 2.60; sentences of ECMA 2nd parts 3-4 and OSTA 1.02-2.50 absent (normalised) from the newer text are added, tagged
with the revision.
Self-check: table rows counted a second way (plain line scan from header line to figure line / prose), keyword tokens counted
in emitted sentences vs in the plain text of the same sections.
"""
import argparse, os, re, sys
from collections import Counter
from pathlib import Path

DOCS = [("ecma-167-3rd", "ecma-167/3rd-edition/ECMA-167_3rd.txt", True),
        ("ecma-167-2nd", "ecma-167/2nd-edition/ECMA-167_2nd.txt", True),
        ("udf-1.02", "osta-udf/1.02/udf102.txt", False), ("udf-1.50", "osta-udf/1.50/udf150.txt", False),
        ("udf-2.00", "osta-udf/2.00/udf200.txt", False), ("udf-2.01", "osta-udf/2.01/udf201.txt", False),
        ("udf-2.50", "osta-udf/2.50/udf250.txt", False), ("udf-2.60", "osta-udf/2.60/udf260.txt", False)]
HEAD = re.compile(r"^\s{0,12}(\d+(?:\.\d+)*)\s+([A-Z][^\t]{1,100}?)\s*$")
TOCEND = re.compile(r"(\.{3,}|\s\d+(/\d+)?\s*$)")
PART = re.compile(r"^\s*Part (\d)\s*:\s*[A-Z]")
THDR = re.compile(r"^\s*(R?BP|Offset)\s+(Length|Name)\b")
ROW = re.compile(r"^\s*(\d+(?:[+*]\w+)?)\s+(\d+(?:[*+]\w+)?|[A-Z][A-Z_]*\w*(?:[*+]\w+)?|N)(?:\s+(\S.*))?$")
LOWER = re.compile(r"^\s*\d+\s+[a-z]")
FOOT = re.compile(r"^\s*-\s*\d+/\d+\s*-\s*$|^\s*UDF \d\.\d+\s+\d+\s+.*\d{4}\s*$")
FIG = re.compile(r"^\s*Figure \d+")
KW = re.compile(r"\b(shall not|shall|should not|should|must not|must|may not|may|only|always|never|at most|at least|"
                r"no more than|not more than|not exceed|maximum|minimum|multiple of|MUST NOT|MUST|SHALL NOT|SHALL|SHOULD|MAY)\b")
LIMIT = re.compile(r"\b(at most|at least|no more than|not more than|not exceed|maximum|minimum|multiple of)\b")
MARK = "\x00"


def is_row(s):
    return bool(ROW.match(s)) and not LOWER.match(s)


def scan(lines, ecma):
    part = None; section = "(front)"; title = "(front)"
    tables = []; blocks = {}; seen = {}
    i, n = 0, len(lines)
    cur = None
    while i < n:
        s = lines[i].rstrip()
        if cur is None:
            pm = PART.match(s)
            if pm and not TOCEND.search(s):
                part = pm.group(1)
            h = HEAD.match(s)
            if h and not TOCEND.search(s) and not THDR.match(s):
                section = (f"{part}/" if ecma and part else "") + h.group(1)
                title = h.group(2).strip()
                blocks.setdefault(section, []).append((i + 1, MARK))
                i += 1; continue
            if THDR.match(s):
                k = (section, title); seen[k] = seen.get(k, 0) + 1
                cur = {"section": section, "title": title, "ord": seen[k], "rows": [], "blank": 0, "part": part}
                tables.append(cur); i += 1; continue
            if s.strip() and not FOOT.match(s):
                blocks.setdefault(section, []).append((i + 1, s.strip()))
            i += 1; continue
        if not s.strip():
            cur["blank"] += 1; i += 1; continue
        if FOOT.match(s):
            i += 1; continue
        if FIG.match(s):
            cur = None; i += 1; continue
        m = ROW.match(s)
        if m and is_row(s) and cur["blank"] <= 2:
            cur["rows"].append([m.group(3) or "", m.group(1), m.group(2), i + 1, s.strip()]); cur["blank"] = 0
            i += 1; continue
        indent = len(s) - len(s.lstrip())
        if not cur["rows"] and indent > 8 and len(s.strip()) < 70:
            i += 1; continue  # second header line (e.g. "Name") before the first row
        if cur["rows"] and cur["blank"] <= 1 and indent > 8 and not HEAD.match(s) and len(s.strip()) < 70 and not s.strip().startswith("�"):
            cur["rows"][-1][0] = (cur["rows"][-1][0] + " | " + s.strip()).strip(" |")
            cur["blank"] = 0; i += 1; continue
        cur = None  # table ended; reprocess this line as text
    return tables, blocks


def sentences(blk):
    out = []; buf = ""; offs = []

    def flush():
        nonlocal buf, offs
        if buf.strip():
            for m in re.finditer(r"\S.*?(?:(?<=[.;?])(?=\s+(?:[A-Z0-9(#\"•�]))|$)", buf, re.S):
                t = m.group(0).strip()
                if len(t) < 8:
                    continue
                ln = offs[0][1]
                for o, l in offs:
                    if o <= m.start():
                        ln = l
                out.append((ln, re.sub(r"\s+", " ", t)))
        buf = ""; offs = []
    for ln, t in blk:
        if t == MARK:
            flush(); continue
        offs.append((len(buf), ln)); buf += t + " "
    flush()
    return out


def norm(t):
    return re.sub(r"[^a-z0-9]", "", t.lower())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src-root"); ap.add_argument("--out-dir", default=".")
    a = ap.parse_args()
    root = Path(a.src_root or os.environ.get("CORPUS_SRC") or Path.home() / ".cache" / "corpus-src")
    data = {}
    for name, rel, ecma in DOCS:
        p = root / rel
        if not p.is_file():
            print(f"error: missing {p}", file=sys.stderr); return 2
        data[name] = (rel, ecma, p.read_text(encoding="utf-8", errors="replace").splitlines())
    scanned = {k: scan(v[2], v[1]) for k, v in data.items()}
    layout, rules = [], []
    udf_order = [d[0] for d in DOCS if d[0].startswith("udf-")]
    for name, rel, ecma in DOCS:
        if name == "ecma-167-2nd":
            continue
        pname = None
        if not ecma:
            idx = udf_order.index(name); pname = udf_order[idx - 1] if idx else None
        prevmap = {}
        if pname:
            for t in scanned[pname][0]:
                prevmap[(norm(t["title"]), t["ord"])] = [(norm(r[0].split(" | ")[0]), r[1], r[2]) for r in t["rows"]]
        for t in scanned[name][0]:
            if not t["rows"] or (ecma and t["part"] not in ("2", "3", "4")):
                continue
            sig = [(norm(r[0].split(" | ")[0]), r[1], r[2]) for r in t["rows"]]
            tag = ""
            if pname:
                old = prevmap.get((norm(t["title"]), t["ord"]))
                if old == sig:
                    continue
                tag = f"UDF {name[4:]} " + ("adds this table" if old is None else f"changes this table (vs {pname[4:]})") + ". "
            group = f"{name} {t['section']} {t['title']}" + (f" (table {t['ord']})" if t["ord"] > 1 else "")
            expect = 0
            for item, bp, ln_, line, raw in t["rows"]:
                flag = ""
                if expect is not None and bp.isdigit() and int(bp) != expect:
                    flag = f"OFFSET-CHECK: BP {bp}, previous BP+length = {expect}. "
                expect = int(bp) + int(ln_) if bp.isdigit() and ln_.isdigit() else None
                parts = item.split(" | ")
                it = re.split(r"\s{2,}", parts[0].strip())[0] or "(unnamed)"
                if ecma and len(parts) > 1:  # ECMA name wrapped onto the next line (not a contents continuation)
                    p1 = re.split(r"\s{2,}", parts[1].strip())[0]
                    if re.match(r"[A-Z]", p1) and not re.match(r"(Uint|Int|bytes|dstring|tag\b|regid|timestamp|charspec|extent_ad|lb_addr|long_ad|short_ad|#)", p1, re.I):
                        it = (it + " " + p1).strip()
                if not ecma:
                    flag += "OSTA text conversion may shuffle name/contents columns. "
                layout.append((it, group, f"{bp}:{ln_}", f"{name}:{line}", "table", (tag + flag + "text: " + item)[:400]))

    def rule_sents(name):
        res = []
        for sec, blk in scanned[name][1].items():
            if data[name][1] and sec.split("/")[0] not in ("3", "4"):
                continue
            nn = 0
            for ln, snt in sentences(blk):
                if KW.search(snt) and "RFC" not in snt:
                    nn += 1; res.append((sec, nn, ln, snt))
        return res
    allr = {}
    for name, newer in (("ecma-167-3rd", None), ("ecma-167-2nd", "ecma-167-3rd"), ("udf-2.60", None), ("udf-2.50", "udf-2.60"),
                        ("udf-2.01", "udf-2.60"), ("udf-2.00", "udf-2.60"), ("udf-1.50", "udf-2.60"), ("udf-1.02", "udf-2.60")):
        rs = rule_sents(name); allr[name] = rs
        known = {norm(r[3]) for r in allr[newer]} if newer else set()
        emit = rs if newer is None else [r for r in rs if norm(r[3]) not in known]
        tag = "" if newer is None else f"[{name} differs from {newer}: sentence not in {newer}] "
        for sec, nn, ln, snt in emit:
            k = KW.search(snt).group(1)
            rules.append((f"{name} {sec}#{nn}", f"{name} {sec}", k, f"{name}:{ln}", "text",
                          (tag + ("[limit] " if LIMIT.search(snt) else "") + snt)[:600], snt, name))
    bad = []
    for name, rel, ecma in DOCS:
        if name == "ecma-167-2nd":
            continue
        c1 = sum(len(t["rows"]) for t in scanned[name][0])
        c2 = 0; intab = False; gap = 0
        for ln in data[name][2]:
            if THDR.match(ln):
                intab = True; gap = 0; continue
            if not intab:
                continue
            if not ln.strip():
                gap += 1; continue
            if FIG.match(ln):
                intab = False; continue
            if FOOT.match(ln):
                continue
            if is_row(ln) and gap <= 2:
                c2 += 1; gap = 0; continue
            if (len(ln) - len(ln.lstrip()) > 8 and gap <= 1 and len(ln.strip()) < 70 and not HEAD.match(ln)
                    and not ln.strip().startswith("�")):
                gap = 0; continue
            intab = False
        if c1 != c2:
            bad.append(f"layout {name}: {c1} vs {c2}")
    for name in ("ecma-167-3rd", "udf-2.60"):
        e = sum(len(KW.findall(r[6])) for r in rules if r[7] == name)
        raw = 0
        for sec, blk in scanned[name][1].items():
            if data[name][1] and sec.split("/")[0] not in ("3", "4"):
                continue
            raw += len(KW.findall(" ".join(t for _, t in blk if t != MARK)))
        print(f"rules {name}: keyword tokens in emitted sentences {e}, in plain text {raw}")
        if abs(raw - e) > 0.05 * raw:
            bad.append(f"rules {name}: {e} vs plain {raw}")
    out = Path(a.out_dir)
    for rel, rows in (("on-disk/spec-layout.tsv", layout), ("invariant/spec-rules.tsv", rules)):
        (out / rel).parent.mkdir(parents=True, exist_ok=True)
        seen = set(); lines = ["item\tgroup\tvalue\tkey\tref\thow\tnotes"]
        for r in rows:
            key = "|".join(r[:3]).replace("\t", " ")
            if key in seen:  # unique three-part key: later duplicate's item becomes <item>@<data-row number>
                r = (f"{r[0]}@{len(lines)}",) + tuple(r[1:])
                key = "|".join(r[:3]).replace("\t", " ")
                assert key not in seen, key
            seen.add(key)
            lines.append("\t".join(c.replace("\t", " ") for c in r[:3]) + "\t" + key + "\t"
                         + "\t".join(c.replace("\t", " ") for c in r[3:6]))
        (out / rel).write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    c = Counter(r[1].split(" ")[0] for r in layout); d = Counter(r[1].split(" ")[0] for r in rules)
    print("layout rows", len(layout), dict(c)); print("rule rows", len(rules), dict(d))
    print("offset-check flags", sum(1 for r in layout if "OFFSET-CHECK" in r[5]))
    if bad:
        print("SELF-CHECK MISMATCH: " + "; ".join(bad)); return 1
    print("self-check ok"); return 0


if __name__ == "__main__":
    sys.exit(main())
