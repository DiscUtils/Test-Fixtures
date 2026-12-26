#!/usr/bin/env python
"""NetBSD UDF reader/fsck check sites -> TSV (item group value key ref how notes).
Run: python -I other_checks.py --out FILE [--src-root DIR] [--netbsd-tag TAG]
Needs sys/fs/udf/*.c and sbin/fsck_udf/main.c in SRC_ROOT/src/<tag>. Exits non-zero on missing files/empty result.
Rows: a line that returns/sets an errno, or prints/panics a message about bad bytes, or calls a tag/CRC/validity check.
item=enclosing function, group=file, value=line. how=governing condition | triggering line. Self-check: counts
candidate lines a second way (per-line scan without function tracking) and compares."""
import re, sys, os, argparse
from pathlib import Path
ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True)
ap.add_argument("--src-root", default=os.environ.get("CORPUS_SRC") or str(Path.home()/".cache/corpus-src"))
ap.add_argument("--netbsd-tag", default="netbsd-10-branch-867ccd5d")
a = ap.parse_args()
root = Path(a.src_root)/"src"/a.netbsd_tag
files = sorted((root/"sys/fs/udf").glob("*.c")) + [root/"sbin/fsck_udf/main.c"]
if not all(f.exists() for f in files) or len(files) < 2: sys.exit("missing sources under %s" % root)
ERR = re.compile(r"\b(return\s*\(?\s*|error\s*=\s*|err\s*=\s*)\(?(E[A-Z]{2,}|-1)\b")
MSG = re.compile(r"(printf|DPRINTF|errx|warnx|warn|err|panic|UDF_WARN|log)\s*\(.*?(bad|invalid|corrupt|wrong|unsupported|mismatch|checksum|crc|illegal|unknown|unexpected|too (big|large|small|many)|fix|repair|overlap|not (valid|found|supported|match|allowed|a )|incorrect|inconsist|fail|should|lost|missing|damag|garbage|broken)", re.I)
CALL = re.compile(r"\b(udf_check_tag\w*|udf_validate_tag\w*|udf_check_tag_payload|udf_check_tag_net|udf_tagsize|udf_calc_tag_malloc_size|udf_check_\w+|udf_verify\w*|udf_check_integrity\w*|udf_sanity\w*|udf_bound\w*|udf_check_\w+|check_\w+)\s*\(")
FUNC = re.compile(r"^([A-Za-z_]\w*)\s*\(")
COND = re.compile(r"^\s*(\}\s*)?(else\s+)?(if|while|for|switch)\b|^\s*case\b")
rows = []; seen = set(); cand2 = 0; cand1 = 0
def is_cand(l): return bool(ERR.search(l) or MSG.search(l) or CALL.search(l))
for f in files:
    rel = f.relative_to(root).as_posix()
    L = f.read_text(errors="replace").splitlines()
    fn = "(file scope)"; depth = 0; incom = False
    for i, raw in enumerate(L):
        l = raw
        if FUNC.match(l) and not l.startswith(("if","while","for","switch","return","else")) and (i > 0 and L[i-1].strip() and not L[i-1].startswith((" ","\t","#","/","*","}")) or i>0 and not L[i-1].strip()):
            fn = FUNC.match(l).group(1)
        s = l.strip()
        if s.startswith(("/*","*","//")) and not s.startswith("*/"): 
            continue
        if is_cand(l): cand2 += 1
        else: continue
        if re.match(r"\s*(static\s+)?[\w\s\*]+\budf_check_\w+\s*\([^;]*\)\s*$", l) and not l.startswith((" ","\t")): continue
        # governing condition: nearest preceding if/case line within 8 lines
        cond = ""
        for j in range(i, max(i-9, -1), -1):
            if COND.match(L[j]) and j != i or (j == i and COND.match(L[j])):
                cond = " ".join(x.strip() for x in L[j:j+2] if x.strip())[:160]; break
        what = s[:140]
        how = (cond + " | " if cond and cond != what else "") + what
        key = "%s|%s|%d" % (fn, rel, i+1)
        if key in seen: continue
        seen.add(key); cand1 += 1
        kind = "repair" if re.search(r"fix|repair|correct|write|update", s, re.I) and "fsck" in rel else ("check-call" if CALL.search(l) and not ERR.search(l) and not MSG.search(l) else "report")
        rows.append((fn, rel, str(i+1), key, "netbsd:%s:%d %s" % (rel, i+1, fn), how.replace("\t"," "), kind + "; lead only, behaviour in notes per rules.md"))
if not rows: sys.exit("empty result")
if cand1 != cand2: sys.exit("self-check failed: %d vs %d" % (cand1, cand2))
with open(a.out, "w", newline="\n") as o:
    o.write("item\tgroup\tvalue\tkey\tref\thow\tnotes\n")
    for r in rows: o.write("\t".join(r) + "\n")
from collections import Counter
c = Counter(r[1] for r in rows)
print("rows=%d groups=%d selfcheck=ok " % (len(rows), len(c)) + " ".join("%s=%d" % kv for kv in c.items()))
