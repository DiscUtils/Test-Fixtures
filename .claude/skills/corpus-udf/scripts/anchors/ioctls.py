#!/usr/bin/env python3
"""UDF anchor list: ioctls (lists/recipe/ioctls.tsv).
Groups: defined (every UDF_* _IO* macro of include/uapi/linux/udf_fs_i.h; value = request number on a 64-bit ABI, hex; expression
in notes), handled (every `case UDF_*` label of the ioctl function in fs/udf/file.c; notes = calls made in the case).
Required from linux v2.6.12 (before: one not-present row).
Run: python ioctls.py --out OUT.tsv [--src-root DIR] [--at-tag linux=TAG]
Needs: Python 3.8+. Exit: 0 ok, 1 usage, 2 missing input, 3 parse failure, 4 self-check mismatch.
Self-check: defined count vs a plain count of '#define UDF_..._IO' lines; handled labels vs all 'case UDF_' labels in file.c.
"""
import os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from recipe_common import *

RF = {"linux": (2, 6, 12)}
SIZES = {"int": 4, "void *": 8, "void*": 8, "long": 8}
DIR = {"_IO": 0, "_IOR": 2, "_IOW": 1, "_IOWR": 3}


def main(a, src, tags):
    R = Rows()
    H, F = "include/uapi/linux/udf_fs_i.h", "fs/udf/file.c"
    h, note = src.read("linux", H, RF)
    if h is None:
        H = "include/linux/udf_fs_i.h"
        h, note = src.read("linux", H, RF)
    if h is None:
        R.absent("udf_ioctl", "defined", note)
        return R, "not present at tag"
    h = strip_comments(h)
    nd = 0
    for m in re.finditer(r"#define\s+(UDF_\w+)\s+(_IO\w*)\s*\(\s*'(.)'\s*,\s*(0x[0-9a-fA-F]+|\d+)\s*(?:,\s*([^)]+?))?\s*\)", h):
        nm, mac, ty, nr, sz = m.groups()
        size = 0
        if sz:
            if sz.strip() not in SIZES:
                raise Fail(3, f"unknown size type {sz} for {nm}")
            size = SIZES[sz.strip()]
        val = (DIR[mac] << 30) | (size << 16) | (ord(ty) << 8) | int(nr, 0)
        R.add(nm, "defined", "0x%08x" % val, f"linux:{H}:{line_of(h, m.start())}", "define",
              f"{mac}('{ty}', {nr}" + (f", {sz.strip()}" if sz else "") + f"); size {size}; 64-bit ABI")
        nd += 1
    nd2 = len(re.findall(r"^\s*#\s*define\s+UDF_\w+\s+_IO", h, re.M))
    f, note = src.read("linux", F, RF)
    f = strip_comments(f)
    fm = re.search(r"\b(\w*udf_ioctl\w*)\s*\([^)]*\)\s*\{", f)
    if not fm:
        raise Fail(3, "ioctl function not found in " + F)
    depth, i = 1, fm.end()
    while depth and i < len(f):
        depth += {"{": 1, "}": -1}.get(f[i], 0)
        i += 1
    body = f[fm.end():i]
    labels = list(re.finditer(r"case\s+(UDF_\w+)\s*:", body))
    for k, m in enumerate(labels):
        end = labels[k + 1].start() if k + 1 < len(labels) else len(body)
        calls = sorted(set(re.findall(r"\b([a-z_]\w+)\s*\(", body[m.end():end])) - {"if", "return", "sizeof", "switch"})
        R.add(m.group(1), "handled", "case", f"linux:{F}:{line_of(f, fm.end() + m.start())}", "table",
              f"in {fm.group(1)}; calls " + ",".join(calls[:8]))
    nh = len(labels)
    nh2 = len(re.findall(r"case\s+UDF_\w+\s*:", f))
    msg = f"ioctls rows={len(R.rows)} defined={nd} handled={nh}; selfcheck defined {nd} vs {nd2}, handled {nh} vs {nh2}"
    if nd != nd2 or nh != nh2:
        raise Fail(4, "SELF-CHECK MISMATCH " + msg)
    return R, msg


if __name__ == "__main__":
    sys.exit(run(main, __doc__))
