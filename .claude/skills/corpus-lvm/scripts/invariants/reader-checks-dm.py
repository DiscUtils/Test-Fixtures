#!/usr/bin/env python3
"""Reader checks of the kernel device-mapper / md targets lvm2 uses (linux drivers/md).
Run: python -I reader-checks-dm.py [--src-root ROOT] [--linux-tag v7.3] [--out FILE]
Needs: linux source tree at ROOT/linux/TAG (default ROOT=$CORPUS_SRC or ~/.cache/corpus-src). Plain text parse
(function = col-0 header followed by col-0 '{' ... col-0 '}'); no libraries.
Columns: item group value key ref how notes. item=function (or <file-scope>), group=file, value=line.
Exits 1 on a missing file or a self-check mismatch (second count: strong error lines per file vs rows).
"""
import argparse, os, re, sys
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("--src-root", default=os.environ.get("CORPUS_SRC") or str(Path.home() / ".cache/corpus-src"))
ap.add_argument("--linux-tag", default="v7.3")
ap.add_argument("--at-tag", default=None)
ap.add_argument("--out", default=".corpus-work/lvm/lists/invariant/reader-checks-dm.tsv")
a = ap.parse_args()
tag = a.at_tag or a.linux_tag
root = Path(a.src_root) / "linux" / tag / "drivers/md"
sfx = f"@{tag}" if a.at_tag else ""

pdd = root / "persistent-data"
pd = sorted(f"persistent-data/{p.name}" for p in pdd.glob("*.c")) if pdd.is_dir() else ["persistent-data/*.c"]
FULL = pd + ["dm-thin-metadata.c", "dm-thin.c", "dm-cache-metadata.c", "dm-cache-target.c", "dm-raid.c",
             "md-bitmap.c", "dm-integrity.c", "dm-writecache.c", "dm-snap-persistent.c", "dm-log.c", "dm-raid1.c"]
MD_FUNCS = {"super_1_load", "super_1_validate", "super_1_rdev_size_change", "super_1_allow_new_offset"}
RAID_NAME = re.compile(r"(sb|super|bitmap)", re.I)
RAID_LINE = re.compile(r"superblock|bitmap|\bsb\b|md_super", re.I)

SITE = re.compile(
    r"\b(DMERR_LIMIT|DMERR|DMWARN|DMCRIT|DMINFO)\s*\(|\b(pr_err|pr_warn|pr_crit|pr_notice|pr_info|pr_err_ratelimited|pr_warn_ratelimited)\s*\(|"
    r"\bsb_error|\bmd_error\s*\(|"
    r"-E(INVAL|ILSEQ|NOSPC|EIO|ENODATA|EBADMSG|EFAULT|ENOMEM|EOPNOTSUPP|ENOENT|ENXIO|EPERM|ENOTSUPP|EBUSY|ERANGE|E2BIG|EOVERFLOW|EAGAIN|EEXIST|ENOTBLK|EUCLEAN)\b|"
    r"\b(crc32c?|crc32_le|csum_\w+|\w*checksum\w*|\w*_csum\w*|csum\w*)\b|"
    r"\b\w*(MAGIC|magic)\w*\b|\b\w*version\w*\s*(!=|==|<|>|>=|<=)|(!=|==|<|>|>=|<=)\s*\w*VERSION\w*|"
    r"\.(check|prepare_for_write)\s*=|struct dm_block_validator")
HDR = re.compile(r"^(?:[A-Za-z_][\w\s\*\(\)]*?\b)?(\w+)\s*\(")


def cl(s):
    return re.sub(r"\s+", " ", s).strip()


def functions(lines):
    out, cand, i, n = [], None, 0, len(lines)
    while i < n:
        l = lines[i]
        if l.startswith("{"):
            if cand:
                j = i + 1
                while j < n and not lines[j].startswith("}"):
                    j += 1
                out.append((cand, i, j))
                i = j
                cand = None
        elif l and not l[0].isspace() and l[0] not in "#}/*{" and not l.rstrip().endswith(";"):
            m = HDR.match(l)
            if m and m.group(1) not in ("if", "while", "for", "switch", "return", "sizeof"):
                cand = m.group(1)
        i += 1
    return out


def joined(lines, i, limit=4):
    txt, k = lines[i].strip(), i
    while txt.count("(") > txt.count(")") and k + 1 < len(lines) and k - i < limit:
        k += 1
        txt += " " + lines[k].strip()
    return cl(txt)


def cond_of(lines, i):
    ind = len(lines[i]) - len(lines[i].lstrip("\t"))
    cur = lines[i].strip()
    if re.match(r"(\}\s*)?(else\s+)?(if|while|switch)\b", cur):
        return joined(lines, i)
    for k in range(i - 1, max(i - 8, -1), -1):
        s = lines[k]
        if not s.strip():
            continue
        ki = len(s) - len(s.lstrip("\t"))
        if ki < ind and re.match(r"\s*(\}\s*)?(else\s+)?(if|while|for|switch|case|default)\b", s):
            return joined(lines, k)
        if ki == 0:
            break
    return ""


rows, miss, selfcount = {}, [], {}


def scan(rel, partial):
    p = root / rel
    if not p.is_file():
        miss.append(rel)
        return
    lines = p.read_text(encoding="utf-8", errors="replace").split("\n")
    fns = functions(lines)
    scope = [None] * len(lines)
    if not partial:
        scope = ["<file-scope>"] * len(lines)
    for name, s, e in fns:
        ok = (partial is None) or (partial == "md" and name in MD_FUNCS) or (partial == "raid" and RAID_NAME.search(name))
        for i in range(max(s - 3, 0), e + 1):
            if ok:
                scope[i] = name
            elif partial == "raid" and RAID_LINE.search(lines[i]):
                scope[i] = name
    cnt = 0
    for i, l in enumerate(lines):
        if scope[i] is None or l.lstrip().startswith(("/*", "*", "//", "#include")):
            continue
        code = re.sub(r'"(?:[^"\\]|\\.)*"', '""', l)
        if not SITE.search(code):
            continue
        if scope[i] == "<file-scope>" and not re.search(r"validator|\.check|prepare_for_write|MAGIC|VERSION|DMERR|DMWARN|-E[A-Z]+", code):
            continue
        cnt += 1
        item, val = scope[i], str(i + 1)
        how = joined(lines, i)
        c = cond_of(lines, i)
        if c and c != how:
            how = f"{c} => {how}"
        kinds = []
        if re.search(r"DMERR|DMWARN|DMCRIT|pr_err|pr_warn|pr_crit|sb_error|md_error", code):
            kinds.append("log")
        m = re.search(r"-E[A-Z0-9]+", code)
        if m:
            kinds.append("errno " + m.group(0))
        if re.search(r"csum|crc|checksum", code, re.I):
            kinds.append("checksum")
        if re.search(r"magic", code, re.I):
            kinds.append("magic")
        if re.search(r"version", code, re.I):
            kinds.append("version")
        if re.search(r"validator|\.check|prepare_for_write", code):
            kinds.append("validator")
        key = f"{item}|{rel}|{val}"
        rows[key] = (item, rel, val, key, f"linux:drivers/md/{rel}:{val} {item}{sfx}", how[:400], "; ".join(kinds))
    selfcount[rel] = cnt


for f in FULL:
    scan(f, None)
scan("md.c", "md")
for f in ("raid1.c", "raid5.c", "raid10.c"):
    scan(f, "raid")
if miss:
    print("ERROR: missing " + ", ".join(miss), file=sys.stderr)
    sys.exit(1)

bygroup = {}
for r in rows.values():
    bygroup[r[1]] = bygroup.get(r[1], 0) + 1
bad = [f for f, c in selfcount.items() if bygroup.get(f, 0) != c]
STRONG = re.compile(r"\b(DMERR_LIMIT|DMERR|DMWARN)\s*\(|return\s+-E(INVAL|ILSEQ|NOSPC)\b")
for f in FULL:
    txt = (root / f).read_text(encoding="utf-8", errors="replace").split("\n")
    sl = {str(n + 1) for n, l in enumerate(txt) if STRONG.search(l) and not l.lstrip().startswith(("/*", "*", "//"))}
    have = {r[2] for r in rows.values() if r[1] == f}
    if sl - have:
        bad.append(f"{f}: lines not in rows {sorted(sl - have, key=int)}")
if not rows or bad:
    print("SELF-CHECK FAILED: " + "; ".join(bad), file=sys.stderr)
    sys.exit(1)
out = Path(a.out)
out.parent.mkdir(parents=True, exist_ok=True)
with open(out, "w", encoding="utf-8", newline="\n") as f:
    f.write("item\tgroup\tvalue\tkey\tref\thow\tnotes\n")
    for r in rows.values():
        f.write("\t".join(x.replace("\t", " ") for x in r) + "\n")
print(f"rows={len(rows)} groups={len(bygroup)} exact-offset=0 absent=0 selfcheck=passed")
print("; ".join(f"{k}={v}" for k, v in sorted(bygroup.items())))
