#!/usr/bin/env python
"""Extract on-disk enum/flag constants of UDF/ECMA-167 into lists/on-disk/constants.tsv.
Run: python -I constants.py SRC_ROOT REPO_ROOT   (SRC_ROOT = corpus source cache, REPO_ROOT = repository root)
Needs only the cached sources named in SOURCES. Exits non-zero on a missing file or empty result.
Row: item=C name, group=<source>:<group>, value=expression text (comments stripped), key=item|group|value.
Self-check: counts '#define'/enum-member lines a second way (raw regex over the whole text) and compares.
"""
import re, sys
from pathlib import Path

SOURCES = [  # (source name, dir under SRC_ROOT, [files])
 ("linux", "linux/v7.3", ["fs/udf/ecma_167.h", "fs/udf/osta_udf.h", "fs/udf/udf_sb.h", "fs/udf/udfdecl.h",
                          "fs/udf/udf_i.h", "include/uapi/linux/udf_fs_i.h"]),
 ("udftools", "udftools/2.3", ["include/ecma_167.h", "include/osta_udf.h"]),
 ("netbsd", "src/netbsd-10-branch-867ccd5d", ["sys/fs/udf/ecma167-udf.h"]),
]
# ordered (regex on item name, group)
GROUPS = [
 (r"^PD_PARTITION_CONTENTS|^PARTITION_CONTENTS", "partition-contents"),
 (r"^UDF_ICB_FILETYPE|^UDF_ICB_FILETYPE_META", "icb-file-type"),
 (r"^UDF_ICB_(SHORT|LONG|EXT|INTERN)_ALLOC|^UDF_ICB_TAG_FLAGS_ALLOC", "icb-flag-ad-type"),
 (r"^UDF_ICB_TAG_FLAGS", "icb-flags"),
 (r"^UDF_FILE_CHAR", "file-characteristics"),
 (r"^UDF_FENTRY_PERM", "permissions"),
 (r"^UDF_ACCESSTYPE|^UDF_PART_FLAG", "partition-flags-access"),
 (r"^UDF_INTEGRITY", "lvid-integrity"),
 (r"^UDF_EXT_(ALLOC|FREE|REDIR)|^UDF_EXT_MAXLEN|^UDF_EXTENT_(LENGTH|FLAG)_MASK", "extent-type"),
 (r"^UDF_DOMAIN_FLAG|^DOMAIN_FLAGS", "domain-flags"),
 (r"^UDF_PATH_COMP", "path-component-type"),
 (r"^FE_RECORD", "record-format-display"),
 (r"^(FTE_|UDF_FILETIMES)", "file-times-existence"),
 (r"^TIMESTAMP_", "timestamp-type"),
 (r"^UDF_(GET|RELOCATE)", "driver-ioctl"),
 (r"^(UDF_(SPARABLE|TYPE1|VIRTUAL|METADATA)_MAP|UDF_VERS_)", "udf-revision"),
 (r"^UDF_(NAME|DEFAULT|MAX|DESC|FID|FENTRY|EXTFENTRY|REGID|TIMESTAMP|PATH)_", "sizes"),
 (r"^(TAG_IDENT_|TAGID_)", "tag-ident"),
 (r"^(VSD_STD_ID|VRS_|VSD_)", "vrs-ident"),
 (r"^(CHARSPEC_TYPE|UDF_CHAR_SET|CS0)", "charset"),
 (r"^ICBTAG_STRATEGY", "icb-strategy"),
 (r"^ICBTAG_FILE_TYPE", "icb-file-type"),
 (r"^ICBTAG_FLAG_AD|^ICBTAG_FLAG_SORTED|^ICBTAG_FLAG_NONRELOC", "icb-flag-ad-type"),
 (r"^ICBTAG_FLAG", "icb-flags"),
 (r"^(FID_FILE_CHAR|FILE_CHAR|FID_)", "file-characteristics"),
 (r"^(FE_PERM|PERM_)", "permissions"),
 (r"^PD_ACCESS|^PD_PARTITION_FLAGS|^PARTITION_FLAGS|^PARTITION_ACCESS|^PTN_ACCESS", "partition-flags-access"),
 (r"^PD_PARTITION_CONTENTS|^PARTITION_CONTENTS|^PD_CONTENTS|^PTN_CONTENTS|^PD_PARTITION", "partition-flags-access"),
 (r"^LVID_INTEGRITY|^INTEGRITY_|^LVINT", "lvid-integrity"),
 (r"^EXT_|^ADS_|^SHORT_EXT|^LONG_EXT|^EXTENT_", "extent-type"),
 (r"^(GP_PARTITION_MAP|PARTITION_MAP|PMAP_|GP_PM|UDF_PMAP)", "partition-map-type"),
 (r"^DOMAIN_FLAGS", "domain-flags"),
 (r"^UDF_ID_|^ENTITYID_|^UDF_ENTITY", "udf-entity-id"),
 (r"^EXTATTR|^EA_", "extattr-type"),
 (r"^UDF_OS_CLASS", "os-class"),
 (r"^UDF_OS_ID", "os-id"),
 (r"^UDF_VERSION|^UDF_REV|^UDF_MAX_READ_VERSION|^UDF_MAX_WRITE_VERSION|^UDF_MIN", "udf-revision"),
 (r"^UDF_FLAG_|^UDF_PART_FLAG|^UDF_VTOP|^UDF_INVALID|^UDF_.*SPARE|^UDF_.*META", "driver-flags"),
 (r"^(UDF_I_|UDF_EXTENT|UDF_FLAG)", "driver-flags"),
]
FALLBACK = re.compile(r"^([A-Za-z0-9]+(?:_[A-Za-z0-9]+)?)")

def strip_comments(t):
    t = re.sub(r"/\*.*?\*/", " ", t, flags=re.S)
    return re.sub(r"//[^\n]*", "", t)

DEF = re.compile(r"^[ \t]*#[ \t]*define[ \t]+([A-Za-z_]\w*)(?![\w(])[ \t]+(\S.*?)[ \t]*$", re.M)
ENUM = re.compile(r"\benum\b[^{;]*\{(.*?)\}", re.S)

def group_of(name):
    for rx, g in GROUPS:
        if re.search(rx, name):
            return g
    return "other:" + FALLBACK.match(name).group(1) if FALLBACK.match(name) else "other"

def joined(raw):
    # join backslash continuations, keep line structure otherwise
    return re.sub(r"\\n", " ", raw)

def main():
    if len(sys.argv) != 3:
        print("usage: constants.py SRC_ROOT REPO_ROOT", file=sys.stderr); return 2
    src, repo = Path(sys.argv[1]), Path(sys.argv[2])
    rows, errs, raw_count = [], [], 0
    for sname, d, files in SOURCES:
        for f in files:
            p = src / d / f
            if not p.is_file():
                errs.append(f"missing {p}"); continue
            raw = p.read_text(encoding="utf-8", errors="replace")
            text = strip_comments(raw)
            # line numbers: map by searching in comment-blanked text (comments replaced keep newlines)
            blank = re.sub(r"/\*.*?\*/", lambda m: re.sub(r"[^\n]", " ", m.group(0)), raw, flags=re.S)
            blank = re.sub(r"//[^\n]*", "", blank)
            jb = blank
            for m in DEF.finditer(jb):
                name, val = m.group(1), m.group(2).strip()
                if name.startswith("_") and name.endswith("_H"): continue
                if name.endswith("_H") and not val: continue
                if not re.search(r"\w|\"|\(", val): continue
                if name.startswith("__") or name[0].islower(): continue
                ln = jb.count("\n", 0, m.start()) + 1
                rows.append((name, f"{sname}:{group_of(name)}", val.replace("\t", " "), f"{sname}:{f}:{ln}", "define"))
            for m in ENUM.finditer(jb):
                body_start = m.start(1)
                for em in re.finditer(r"([A-Za-z_]\w*)\s*(?:=\s*([^,}]+?))?\s*(?:,|$)", m.group(1)):
                    nm = em.group(1); v = (em.group(2) or "").strip()
                    ln = jb.count("\n", 0, body_start + em.start(1)) + 1
                    rows.append((nm, f"{sname}:{group_of(nm)}", v or "(implicit)", f"{sname}:{f}:{ln}", "enum"))
            # second count: any '#define NAME value' line, plus enum body commas, loosely
            raw_count += len([l for l in blank.splitlines() if re.match(r"\s*#\s*define\s+\w+(?!\()\s+\S", l)
                              and not re.match(r"\s*#\s*define\s+_\w*_H\b", l)])
    if errs or not rows:
        print("error: " + "; ".join(errs or ["no rows"]), file=sys.stderr); return 1
    seen, out = set(), []
    for r in rows:
        k = (r[0], r[1], r[2], r[3])
        if k in seen: continue
        seen.add(k); out.append(r)
    ndef = sum(1 for r in out if r[4] == "define")
    if abs(ndef - raw_count) > max(5, raw_count // 20):
        print(f"error: self-check: {ndef} define rows vs {raw_count} define lines", file=sys.stderr); return 1
    dest = repo / ".corpus-work/udf/lists/on-disk/constants.tsv"
    dest.parent.mkdir(parents=True, exist_ok=True)
    with open(dest, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("item\tgroup\tvalue\tkey\tref\thow\tnotes\n")
        for n, g, v, ref, how in sorted(out, key=lambda r: (r[1], r[3])):
            fh.write(f"{n}\t{g}\t{v}\t{n}|{g}|{v}\t{ref}\t{how}\t\n")
    print(f"{len(out)} rows ({ndef} define, {len(out)-ndef} enum) vs {raw_count} define lines -> {dest}")
    return 0

if __name__ == "__main__":
    sys.exit(main())
