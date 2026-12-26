#!/usr/bin/env python3
"""Layout tables and rule sentences of the Microsoft FAT specification (fatgen 1.03, fatgen103.txt).

Run: python -I spec_layout.py --src-root "$CORPUS_SRC" [--out-dir .corpus-work/fat/lists] [--at-tag fatgen=1.03]
Needs: python 3.9+, stdlib; <src-root>/fatgen/<tag>/fatgen103.txt (else git -C <src-root>/fatgen show <tag>:fatgen103.txt).
Writes <out-dir>/on-disk/spec-layout.tsv and <out-dir>/invariant/spec-rules.tsv
(header item group value key ref how notes; key = item|group|value).
fatgen shape: tables are tab-separated cells `Name Offset Size Description`, rows joined by an empty cell. The six tables
(BPB common part, FAT12/16 extension, FAT32 extension, FSInfo, directory entry, long-name entry) are found by their header line.
Exit 1: a table missing, a row offset not the sum of the rows above, or a self-check disagrees (reported on stderr, nothing
fixed). Exit 2: input not found.
REQUIRED_FROM: fatgen 1.03; at an older tag with no such file, one "not present at <tag>" row in each list, exit 0.
Self-check: table rows counted a second way (cells matching a BS_/BPB_/FSI_/DIR_/LDIR_ name followed by two numbers, per
line) and keyword sentences against keyword paragraphs.
"""
import argparse, os, re, subprocess, sys
from pathlib import Path

REQUIRED_FROM = {"fatgen": "1.03"}
FILE = "fatgen103.txt"
HDR = "item\tgroup\tvalue\tkey\tref\thow\tnotes\n"
TITLES = ["Notational Conventions in this Document", "General Comments (Applicable to FAT File System All Types)",
          "Boot Sector and BPB", "FAT Data Structure", "FAT Type Determination", "FAT Volume Initialization",
          "FAT32 FSInfo Sector Structure and Backup Boot Sector", "FAT Directory Structure", "FAT Long Directory Entries",
          "Name Limits and Character Sets", "Name Matching In Short & Long Names", "Naming Conventions and Long Names",
          "Effect of Long Directory Entries on Down Level Versions of", "Validating The Contents of a Directory",
          "Other Notes Relating to FAT Directories"]
TABLES = [("Boot Sector and BPB Structure", "BS_jmpBoot", "BPB_TotSec32"),
          ("FAT12/FAT16 Structure Starting at Offset 36", "BS_DrvNum", "BS_FilSysType"),
          ("FAT32 Structure Starting at Offset 36", "BPB_FATSz32", "BS_FilSysType"),
          ("FSInfo Structure", "FSI_LeadSig", "FSI_TrailSig"),
          ("Directory Entry Structure", "DIR_Name", "DIR_FileSize"),
          ("Long Directory Entry Structure", "LDIR_Ord", "LDIR_Name3")]
KW = re.compile(r"\b(must not|must|should not|should|may not|may|required|never|always|only)\b", re.I)
LIMIT = re.compile(r"(only legal values|legal values|valid values|is always|are always|must be one of)", re.I)
FIELD = re.compile(r"\b((?:BS|BPB|FSI|DIR|LDIR)_\w+)\s*\t\s*(\d+)\s*\t\s*(\d+)\s*\t([^\t]*)")
CODE = re.compile(r"^(//|unsigned char|\{|\}|for\s*\(|return|short |Sum|if\s*\()")
COMP = [("RootDirSectors", r"RootDirSectors\s*="), ("FirstDataSector", r"FirstDataSector\s*="),
        ("CountofClusters", r"CountofClusters\s*="), ("FATSz", r"FATSz\s*="),
        ("FirstSectorofCluster", r"FirstSectorofCluster\s*="), ("FATOffset", r"FATOffset\s*="),
        ("DataSec", r"DataSec\s*="), ("ThisFATSecNum", r"ThisFATSecNum\s*="),
        ("TmpVal1 (FAT size)", r"TmpVal1\s*="), ("LFN checksum", r"Sum\s*=\s*\(\(Sum"),
        ("date encoding", r"Bits 0.4: Day"), ("time encoding", r"Bits 0.4: 2-second"),
        ("FAT type determination", r"CountofClusters\s*<\s*4085")]


def load(src_root, tag):
    p = Path(src_root) / "fatgen" / tag / FILE
    if p.is_file():
        return p.read_text(encoding="utf-8", errors="replace")
    co = Path(src_root) / "fatgen"
    if (co / ".git").exists():
        r = subprocess.run(["git", "-C", str(co), "show", f"{tag}:{FILE}"], capture_output=True)
        if r.returncode == 0:
            return r.stdout.decode("utf-8", "replace")
    return None


def tsv(rows):
    return HDR + "".join("\t".join(c.replace("\t", " ").replace("\n", " ") for c in r) + "\n" for r in rows)


def row(item, group, value, ref, how, notes):
    return [item, group, value, f"{item}|{group}|{value}", ref, how, notes]


def first_sentence(s):
    s = " ".join(s.split())
    m = re.search(r"(?<=[.!?])\s+(?=[A-Z“(])", s)
    return s[:m.start()] if m else s


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--src-root", default=os.environ.get("CORPUS_SRC") or str(Path.home() / ".cache" / "corpus-src"))
    ap.add_argument("--repo-root", default=".")
    ap.add_argument("--out-dir", default=None)
    ap.add_argument("--out", default=None, help="alias of --out-dir")
    ap.add_argument("--at-tag", default="fatgen=1.03")
    a = ap.parse_args()
    out = Path(a.out_dir or a.out or Path(a.repo_root) / ".corpus-work" / "fat" / "lists")
    tag = "1.03"
    for kv in a.at_tag.split(","):
        if kv.startswith("fatgen="):
            tag = kv.split("=", 1)[1]
    (out / "on-disk").mkdir(parents=True, exist_ok=True)
    (out / "invariant").mkdir(parents=True, exist_ok=True)
    text = load(a.src_root, tag)
    if text is None:
        older = False
        m = re.match(r"(\d+)\.(\d+)", tag)
        if m and (int(m.group(1)), int(m.group(2))) < (1, 3):
            older = True
        if older:
            nr = [row("(none)", "", "", f"fatgen:{FILE}:0", "table", f"not present at {tag}")]
            (out / "on-disk" / "spec-layout.tsv").write_text(tsv(nr), encoding="utf-8")
            (out / "invariant" / "spec-rules.tsv").write_text(tsv(nr), encoding="utf-8")
            print(f"fatgen not present at {tag}: one row in each list")
            return 0
        print(f"error: {FILE} not found for fatgen {tag} under {a.src_root}", file=sys.stderr)
        return 2
    L = text.split("\n")
    n = len(L)
    start = next(i for i, l in enumerate(L) if l.startswith("Contents")) + 18
    heads = {}
    for i in range(start, n):
        t = L[i].strip()
        for k, ti in enumerate(TITLES):
            if t == ti or (k == 12 and t.startswith(ti)):
                heads.setdefault(i, f"{k + 1} {ti}")

    def section(i):
        ks = [h for h in heads if h <= i]
        return heads[max(ks)] if ks else "(front)"

    hdr_lines = sorted(i for i, l in enumerate(L) if l.startswith("Name\tOffset"))
    problems, layout = [], []
    if len(hdr_lines) != 6:
        problems.append(f"found {len(hdr_lines)} table headers, expected 6")
    bounds = hdr_lines + [n]
    second = 0
    for ti, hl in enumerate(hdr_lines[:6]):
        end = bounds[ti + 1]
        if ti == 5:
            end = min(n, hl + 20)
        tname, first, last = TABLES[ti]
        flat = "\t".join(L[hl:end])
        rows = FIELD.findall(flat)
        group = f"{section(hl)} / {tname}"
        expect, seen = (36 if ti in (1, 2) else 0), set()  # the two extension tables start at offset 36 by their titles
        names = [r[0] for r in rows]
        if not names or names[0] != first or names[-1] != last:
            problems.append(f"{tname}: first/last row {names[:1]}..{names[-1:]} expected {first}..{last}")
        for nm, off, sz, desc in rows:
            if nm in seen:
                continue
            seen.add(nm)
            off, sz = int(off), int(sz)
            if off != expect:
                problems.append(f"{tname}: {nm} offset {off} != running sum {expect}")
            expect = off + sz
            ln = next((hl + 1 + k for k, l in enumerate(L[hl:end]) if re.search(r"\b" + nm + r"\s*\t", l)), hl + 1)
            layout.append(row(nm, group, f"{off}:{sz}", f"fatgen:{FILE}:{ln}", "table", first_sentence(desc)))
        for l in L[hl:end]:
            second += len(re.findall(r"(?:^|\t)\s*(?:BS|BPB|FSI|DIR|LDIR)_\w+\s*\t\d+\t\d+\t", l))
    paras = []
    for i, l in enumerate(L):
        if i < start or "HYPERLINK" in l[:20]:
            continue
        t = l.replace("\t", " ").strip()
        if t and not CODE.match(t):
            paras.append((i + 1, t))
    rules, cnt = [], {}
    for ln, t in paras:
        sec = section(ln - 1)
        for s in re.split(r"(?<=[.;:!?])\s+(?=[A-Z“(])", t):
            m, lm = KW.search(s), LIMIT.search(s)
            if m or lm:
                cnt[sec] = cnt.get(sec, 0) + 1
                rules.append(row(f"{sec.split()[0]}#{cnt[sec]}", sec, m.group(1).lower() if m else "limit",
                                 f"fatgen:{FILE}:{ln}", "text", s))
    second_kw = sum(1 for ln, t in paras if KW.search(t) or LIMIT.search(t))
    nrules = len(rules)
    comps = []
    for nm, pat in COMP:
        for i, l in enumerate(L):
            if i > start and re.search(pat, l):
                comps.append(row(nm, section(i), "computation", f"fatgen:{FILE}:{i + 1}", "text", " ".join(l.split())[:300]))
                break
        else:
            problems.append(f"computation anchor not found: {nm}")
    rules += comps
    (out / "on-disk" / "spec-layout.tsv").write_text(tsv(layout), encoding="utf-8")
    (out / "invariant" / "spec-rules.tsv").write_text(tsv(rules), encoding="utf-8")
    for name, rs in (("layout", layout), ("rules", rules)):
        keys = [r[3] for r in rs]
        if len(keys) != len(set(keys)):
            problems.append(f"{name}: duplicate keys")
    print(f"layout rows {len(layout)} (second count {second}); rule rows {nrules} + {len(comps)} computations "
          f"(keyword paragraphs {second_kw})")
    if second != len(layout):
        problems.append(f"self-check: {len(layout)} rows vs {second} prefix cells")
    if nrules < second_kw:
        problems.append(f"self-check: {nrules} sentences < {second_kw} keyword paragraphs")
    for p in problems:
        print("PROBLEM:", p, file=sys.stderr)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
