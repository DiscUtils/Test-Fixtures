#!/usr/bin/env python
"""Extract the reader's own checks from linux fs/udf/*.c into a TSV (item group value key ref how notes).
Run: python -I reader_checks.py --out FILE [--src-root DIR] [--linux-tag v7.3]
Needs only the cached linux tree. Exits non-zero on missing files, empty result or failed self-check.
Row = one site: error/warn macro, -E* return, tag/CRC validation call, or validation helper definition.
Self-check: counts matching lines a second way (whole-text regex) and compares with the row count.
"""
import re, sys, os, argparse
from pathlib import Path
ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True)
ap.add_argument("--src-root", default=os.environ.get("CORPUS_SRC") or str(Path.home()/".cache"/"corpus-src"))
ap.add_argument("--linux-tag", default="v7.3")
ap.add_argument("--at-tag", default=None)
a = ap.parse_args()
tag = a.at_tag or a.linux_tag
root = Path(a.src_root)/"linux"/tag/"fs"/"udf"
if not root.is_dir(): sys.exit(f"missing {root}")
files = sorted(root.glob("*.c"))
if not files: sys.exit("no .c files")
SITE = re.compile(r"\b(udf_err|udf_warn|udf_debug|udf_info|pr_err|pr_warn|pr_notice|pr_info|WARN_ON|WARN_ON_ONCE|BUG_ON|BUG|"
                  r"udf_read_tagged|udf_read_ptagged|udf_verify_tag|udf_check_anchor_block|crc_itu_t|udf_checksum|udf_tag_checksum|"
                  r"udf_check_desc|udf_check_vsd|udf_load_\w+|udf_sb_\w*check\w*)\b\s*\(|-E(FSCORRUPTED|IO|INVAL|NOMEM|FBIG|NOSPC|ENOENT|EUCLEAN|PERM|ACCES|ROFS|BADMSG)\b|\bgoto\s+(error_out|out_\w+|out|err\w*)\b")
CORE = re.compile(r"\b(udf_err|udf_warn|pr_err|pr_warn|udf_read_tagged|udf_read_ptagged|crc_itu_t|udf_verify_tag|udf_check_\w+|udf_tag_checksum|udf_checksum\w*|WARN_ON\w*|BUG_ON|BUG)\b\s*\(|-E(FSCORRUPTED|IO|INVAL|BADMSG|EUCLEAN)\b")
HELP = re.compile(r"^(?:static\s+)?(?:inline\s+)?[\w\s\*]+?\b((?:udf_)?(?:\w*(?:check|verify|valid|sanity|checksum|crc)\w*))\s*\(")
FUNC = re.compile(r"^(?:static\s+)?(?:inline\s+)?(?:const\s+)?(?:struct\s+\w+\s*\*?|[a-z_0-9]+\s*\*?|\w+\s*\*)\s*\**(\w+)\s*\(")
def strip(l):
    l = re.sub(r"/\*.*?\*/", "", l); return re.sub(r"//.*", "", l)
rows = []; keys = set(); selfcount = 0
for f in files:
    lines = f.read_text(encoding="utf-8", errors="replace").split("\n")
    func = "(file)"; incom = False; prev = ""
    for i, raw in enumerate(lines, 1):
        l = raw
        if incom:
            if "*/" in l: incom = False; l = l.split("*/",1)[1]
            else: continue
        if "/*" in l and "*/" not in l.split("/*",1)[1]:
            incom = True; l = l.split("/*",1)[0]
        l = strip(l)
        if not l.strip(): continue
        # function header: col-0 line with '(' not ending in ';', next lines to '{'
        if l[:1] not in " \t#}{" and "(" in l and not l.rstrip().endswith(";") and not l.startswith(("typedef","struct ")) or (l.startswith("struct ") and "(" in l and not l.rstrip().endswith(";")):
            m = re.search(r"(\w+)\s*\(", l)
            if m and m.group(1) not in ("if","for","while","switch","return"):
                func = m.group(1)
                if HELP.match(l) or re.search(r"check|verify|valid|sanity|crc|checksum", func):
                    k = f"{func}|{f.name}|def"
                    if k not in keys:
                        keys.add(k)
                        rows.append((func, f.name, "def", k, f"linux:fs/udf/{f.name}:{i} {func}", "validation helper definition: "+l.strip()[:140], ""))
                continue
        for m in CORE.finditer(l):
            what = m.group(0).rstrip("( ").strip()
            # condition context: nearest preceding if/while line within 4 lines
            ctx = ""
            for j in range(i-1, max(0, i-6), -1):
                p = strip(lines[j-1]).strip()
                if re.match(r"(if|else if|while|switch|for)\b|\}?\s*else", p) or p.startswith(("if (","if(")):
                    ctx = p; break
            how = (("cond: "+ctx[:160]+" | ") if ctx else "") + "site: " + l.strip()[:160]
            k = f"{func}|{f.name}|{i}"
            if k in keys: continue
            keys.add(k)
            rows.append((func, f.name, str(i), k, f"linux:fs/udf/{f.name}:{i} {func}", how, what))
    # second count: whole-text regex over comment-stripped text
    txt = re.sub(r"/\*.*?\*/", "", "\n".join(lines), flags=re.S)
    for ln in txt.split("\n"):
        l = strip(ln)
        if l[:1] in ' 	#}{' or not l.strip() or not CORE.search(l) : 
            selfcount += 1 if (CORE.search(l) and l[:1] in ' 	#}{') else 0
        # col-0 header lines are definitions, counted as def rows
nsite = sum(1 for r in rows if not r[2] == "def")
# distinct-line count compare (a row per line per function; multiple matches on a line collapse)
if os.environ.get("DBG"): pass
if nsite != selfcount:
    sys.exit(f"self-check failed: rows {nsite} vs lines {selfcount}")
if not rows: sys.exit("empty result")
Path(a.out).parent.mkdir(parents=True, exist_ok=True)
with open(a.out, "w", encoding="utf-8", newline="\n") as o:
    o.write("item\tgroup\tvalue\tkey\tref\thow\tnotes\n")
    for r in rows: o.write("\t".join(x.replace("\t"," ") for x in r)+"\n")
from collections import Counter
c = Counter(r[1] for r in rows)
print(f"rows {len(rows)} sites {nsite} groups {len(c)} selfcheck ok")
for g,n in sorted(c.items()): print(g, n, file=sys.stderr)
