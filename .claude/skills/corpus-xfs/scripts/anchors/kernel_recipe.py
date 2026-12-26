#!/usr/bin/env python3
"""XFS kernel recipe vocabulary: mount options, ioctls, fsxattr flags, errortag/sysfs knobs.
Run: python kernel_recipe.py --out-dir DIR [--src-root ROOT] [--at-tag linux=v3.1]
Needs: linux tree at <src-root>/linux/<tag> (default v7.3). Writes mount-options.tsv and ioctls.tsv in DIR.
Exit 1 on missing inputs at the pinned tag or a self-check mismatch. The tables are macro lists, so they are read as
text; the self-check counts the same items with a second, looser pattern."""
import argparse, os, re, sys, subprocess
from collections import Counter

HDR = "item\tgroup\tvalue\tkey\tref\thow\tnotes"
REQUIRED_FROM = {"fs/xfs/xfs_super.c": "v2.6.12", "fs/xfs/libxfs/xfs_fs.h": "v5.2", "fs/xfs/xfs_ioctl.c": "v2.6.12",
                 "fs/xfs/libxfs/xfs_errortag.h": "v5.2", "fs/xfs/xfs_sysfs.c": "v5.2",
                 "include/uapi/linux/fs.h": "v2.6.12"}
ap = argparse.ArgumentParser()
ap.add_argument("--src-root", default=os.environ.get("CORPUS_SRC") or os.path.expanduser("~/.cache/corpus-src"))
ap.add_argument("--out-dir", "--out", dest="out", required=True)
ap.add_argument("--at-tag", default="")
a = ap.parse_args()
tag = "v7.3"
for p in a.at_tag.split(","):
    if p.startswith("linux="):
        tag = p[6:]
pinned = tag == "v7.3"
root = os.path.join(a.src_root, "linux", tag)
rows, errs, seen = [], [], set()
MO_FILE = "fs/xfs/xfs_super.c"


def vkey(t):
    return tuple(int(x) for x in re.findall(r"\d+", t))


OTHER = {"fs/xfs/xfs_super.c": ["fs/xfs/linux-2.6/xfs_super.c"], "fs/xfs/libxfs/xfs_fs.h": ["fs/xfs/xfs_fs.h"],
         "fs/xfs/xfs_ioctl.c": ["fs/xfs/linux-2.6/xfs_ioctl.c"], "fs/xfs/xfs_ioctl32.c": ["fs/xfs/linux-2.6/xfs_ioctl32.c"],
         "include/uapi/linux/fs.h": ["include/linux/fs.h"], "fs/xfs/libxfs/xfs_errortag.h": ["fs/xfs/xfs_error.h"]}
actual = {}


def in_tree(rel):
    """True if the tag's tree has the path (no blob is fetched)."""
    r = subprocess.run(["git", "-C", root, "ls-tree", "--name-only", tag, "--", rel], capture_output=True, text=True)
    return bool(r.returncode == 0 and r.stdout.strip())


def read(rel):
    for r in [rel] + OTHER.get(rel, []):
        L = read_one(r)
        if L is not None:
            actual[rel] = r
            return L
    return None


def read_one(rel):
    p = os.path.join(root, rel)
    if os.path.exists(p):
        return open(p, encoding="utf-8", errors="replace").read().split("\n")
    for co in (os.path.join(a.src_root, "linux", ".git"), os.path.join(a.src_root, "linux", "checkout")):
        if os.path.isdir(co):
            r = subprocess.run(["git", "-C", co, "show", f"{tag}:{rel}"], capture_output=True, text=True)
            if r.returncode == 0:
                return r.stdout.split("\n")
    return None


def add(item, group, value, ref, how, notes=""):
    p = ref.split(":")
    if len(p) == 3 and p[1] in actual:
        ref = f"{p[0]}:{actual[p[1]]}:{p[2]}"
    k = f"{item}|{group}|{value}"
    if k in seen:
        return
    seen.add(k)
    rows.append((item, group, value, k, ref, how, notes))


def need(rel):
    L = read(rel)
    if L is None:
        if pinned:
            errs.append(f"missing {rel} at {tag}")
        else:
            have = [r for r in [rel] + OTHER.get(rel, []) if in_tree(r)]
            if not have:
                add(rel, "absent", "", f"linux:{rel}:0", "table", f"not present at {tag}")
            elif rel == "include/uapi/linux/fs.h":
                add(rel, "not-read", "", f"linux:{have[0]}:0", "table", f"in the {tag} tree but not in the checkout; not read")
            else:
                errs.append(f"{have[0]} is in the {tag} tree but cannot be read")
    return L


def ioc(expr):
    m = re.match(r"_(IO|IOR|IOW|IOWR)\s*\(\s*'(.)'\s*,\s*(\d+)", expr.strip())
    return f"{m.group(1)}:{m.group(2)}:{m.group(3)}" if m else None


# ---- mount options
mo_exp = 0
L = need(MO_FILE)
if L:
    inT = False
    for i, l in enumerate(L, 1):
        if re.search(r"fs_parameter_spec\s+xfs_fs_parameters\[\]", l):
            inT = True
            continue
        if inT and l.startswith("};"):
            break
        if inT:
            m = re.match(r"\s*fsparam_(\w+)\(\s*\"([^\"]+)\"\s*(?:,\s*(\w+))?", l)
            if m:
                typ, name, opt = m.groups()
                add(name, typ, opt or "", f"linux:{MO_FILE}:{i}", "table", f"fsparam_{typ}")
    if not rows:
        for i, l in enumerate(L, 1):
            m = re.match(r"\s*\{\s*(Opt_\w+)\s*,\s*\"([^\"]+)\"", l)
            if m:
                add(m.group(2), "match_table", m.group(1), f"linux:{MO_FILE}:{i}", "table", l.strip())
        for i, l in enumerate(L, 1):
            m = re.match(r"#define\s+(MNTOPT_\w+)\s+\"([^\"]+)\"", l)
            if m:
                add(m.group(2), "mntopt", m.group(1), f"linux:{MO_FILE}:{i}", "define", "old strcmp-parsed option")
    mo_exp = sum(1 for l in L if re.search(r"\bfsparam_\w+\(\s*\"", l)) if pinned else 0
if L and not pinned and not any(r[1] in ("match_table", "mntopt") or r[2] for r in rows):
    f = "fs/xfs/xfs_vfsops.c"
    for i, l in enumerate(read(f) or [], 1):
        m = re.match(r"#define\s+(MNTOPT_\w+)\s+\"([^\"]+)\"", l)
        if m:
            add(m.group(2), "mntopt", m.group(1), f"linux:{f}:{i}", "define", "old strcmp-parsed option")
if L and not pinned and not rows:
    errs.append(f"no mount options found at {tag}")
mo_n = len(rows)

# ---- ioctls
fsh = need("include/uapi/linux/fs.h")
fsdef = {}
if fsh:
    for i, l in enumerate(fsh, 1):
        m = re.match(r"#define\s+(FS_IOC\w*|FITRIM|FICLONE\w*|FIDEDUPERANGE|FIFREEZE|FITHAW)\s+(.+?)\s*(/\*.*)?$", l)
        if m and "(" in m.group(2):
            fsdef[m.group(1)] = (m.group(2), i)
xf = need("fs/xfs/libxfs/xfs_fs.h")
xdef = {}
if xf:
    for i, l in enumerate(xf, 1):
        m = re.match(r"#define\s+(XFS_IOC_\w+)\s+(.+?)\s*(/\*.*)?$", l)
        if m and not l.rstrip().endswith("\\"):
            xdef[m.group(1)] = (m.group(2).strip(), i, (m.group(3) or "").strip())
handled = {}
for f in ("fs/xfs/xfs_ioctl.c", "fs/xfs/xfs_ioctl32.c", "fs/xfs/xfs_handle.c", "fs/xfs/xfs_exchrange.c"):
    T = read(f)
    f = actual.get(f, f)
    if T is None:
        if f == "fs/xfs/xfs_ioctl.c" and pinned:
            errs.append(f"missing {f} at {tag}")
        continue
    for i, l in enumerate(T, 1):
        m = re.match(r"\s*case\s+((?:XFS_IOC|FS_IOC|FITRIM|FICLONE|FIDEDUPERANGE|FIFREEZE|FITHAW)\w*)\s*:", l)
        if m:
            handled.setdefault(m.group(1), f"{f}:{i}")
for name, (expr, ln, cm) in xdef.items():
    d = ioc(expr)
    note = f"#define {name} {expr}"
    if d is None and expr in fsdef:
        d = ioc(fsdef[expr][0])
        note += f" -> {fsdef[expr][0]}"
    if name in handled:
        note += f"; handled in {handled[name]}"
    if d:
        add(name, "ioctl", d, f"linux:fs/xfs/libxfs/xfs_fs.h:{ln}", "define", note + " (value = macro:type:nr)")
    else:
        add(name, "ioctl-flag", expr, f"linux:fs/xfs/libxfs/xfs_fs.h:{ln}", "define", note + (" " + cm if cm else ""))
for name, where in handled.items():
    if name.startswith("XFS_IOC"):
        continue
    if name in fsdef:
        add(name, "fs_ioc", ioc(fsdef[name][0]) or fsdef[name][0], f"linux:include/uapi/linux/fs.h:{fsdef[name][1]}",
            "define", f"{fsdef[name][0]}; handled in {where}")
    else:
        add(name, "fs_ioc", "", f"linux:{where}", "table", "case label; definition not in include/uapi/linux/fs.h")
xfl = 0
if fsh:
    for i, l in enumerate(fsh, 1):
        m = re.match(r"#define\s+(FS_XFLAG_\w+)\s+(0x[0-9a-fA-F]+|\d+|\(?1\s*<<\s*\d+\)?)", l)
        if m:
            add(m.group(1), "fsxattr", m.group(2), f"linux:include/uapi/linux/fs.h:{i}", "define", l.strip()[:120])
            xfl += 1

# ---- errortag + sysfs
et = need("fs/xfs/libxfs/xfs_errortag.h")
et_n = et_exp = 0
if et and actual["fs/xfs/libxfs/xfs_errortag.h"].endswith("xfs_error.h"):
    for i, l in enumerate(et, 1):
        m = re.match(r"#define\s+XFS_ERRTAG_(\w+)\s+(\d+)", l)
        if m and m.group(1) != "MAX":
            add(m.group(1).lower(), "errortag", m.group(2), f"linux:fs/xfs/libxfs/xfs_errortag.h:{i}", "define",
                f"XFS_ERRTAG_{m.group(1)}")
elif et:
    nums = {}
    for i, l in enumerate(et, 1):
        m = re.match(r"#define\s+XFS_ERRTAG_(\w+)\s+(\d+)", l)
        if m:
            nums[m.group(1)] = m.group(2)
    for i, l in enumerate(et, 1):
        m = re.match(r"\s*XFS_ERRTAG\(\s*(\w+)\s*,\s*(\w+)\s*,\s*(.+?)\s*\)\s*\\?\s*$", l)
        if m:
            t, nm, df = m.groups()
            add(nm, "errortag", nums.get(t, ""), f"linux:fs/xfs/libxfs/xfs_errortag.h:{i}", "table",
                f"XFS_ERRTAG_{t}; default {df}; sysfs errortag/{nm}; mount errortag={nm}")
            et_n += 1
    et_exp = sum(1 for l in et if "XFS_ERRTAG(" in l and not l.lstrip().startswith(("#", "*", "/")))
sy = need("fs/xfs/xfs_sysfs.c")
sy_n = sy_exp = 0
if sy:
    cur = None
    for i, l in enumerate(sy, 1):
        m = re.match(r"static struct attribute \*(\w+)\[\]", l)
        if m:
            cur = m.group(1)
            continue
        if cur and l.startswith("};"):
            cur = None
        m = re.match(r"\s*(?:.*\s)?ATTR_LIST\((\w+)\)", l)
        if m and (cur or "sysfs_create_file" in sy[i - 2]):
            cur = cur or "sysfs_create_file"
            add(m.group(1), "errortag", f"sysfs:{cur}", f"linux:fs/xfs/xfs_sysfs.c:{i}", "table", f"sysfs attribute in {cur}")
            sy_n += 1
            if cur == "sysfs_create_file":
                cur = None
    sy_exp = sum(1 for l in sy if "ATTR_LIST(" in l and "#define" not in l)
if pinned:
    got = sum(1 for r in rows[:mo_n] if r[1] != "absent")
    if got != mo_exp:
        errs.append(f"mount-options selfcheck {got} vs {mo_exp}")
    if et_n != et_exp:
        errs.append(f"errortag selfcheck {et_n} vs {et_exp}")
    if sy_n != sy_exp:
        errs.append(f"sysfs selfcheck {sy_n} vs {sy_exp}")
    xd2 = len(re.findall(r"^#define\s+XFS_IOC_\w+\s+\S", "\n".join(xf or []), re.M))
    if xd2 < len(xdef):
        errs.append(f"ioctl selfcheck {len(xdef)} vs {xd2}")
    if not xdef or not xfl:
        errs.append("no ioctls or fsxattr rows")

os.makedirs(a.out, exist_ok=True)
for fn, part in (("mount-options.tsv", rows[:mo_n]), ("ioctls.tsv", rows[mo_n:])):
    with open(os.path.join(a.out, fn), "w", encoding="utf-8", newline="\n") as f:
        f.write(HDR + "\n")
        for r in part:
            f.write("\t".join(r) + "\n")
print(f"tag={tag} mount={mo_n} other={len(rows) - mo_n} groups={dict(Counter(r[1] for r in rows))} "
      f"selfcheck={'FAIL' if errs else 'ok'}")
for e in errs:
    print("ERROR", e, file=sys.stderr)
sys.exit(1 if errs else 0)
