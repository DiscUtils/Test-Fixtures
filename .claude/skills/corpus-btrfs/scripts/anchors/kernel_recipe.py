#!/usr/bin/env python3
"""kernel_recipe.py - anchor lists "mount-options" and "ioctls" (recipe) for the Btrfs corpus.

Run:   python kernel_recipe.py --out-dir .corpus-work/btrfs/lists/recipe [--src-root DIR] [--at-tag linux=v2.6.29]
Needs: Python 3.8+, stdlib; git on PATH for other tags. Tree <src-root>/linux/v7.3 (other tags: `git show`
       in it, no lazy fetch). --src-root defaults to $CORPUS_SRC, else ~/.cache/corpus-src.

mount-options.tsv: item = option name, group = fsparam type (or "match_table" at old tags), value = an
accepted argument value. ioctls.tsv: ioctls (group "ioctl", value macro:magic:nr), other uapi flag
defines ("ioctl-flag"), VFS ioctls btrfs serves ("fs_ioc"), sysfs features and attributes.
The sources are macro lists, so they are read as text; the self-checks count the same items with a second,
looser pattern. Exit 1 on a missing input at the pinned tag or a mismatch.
"""
import argparse, os, re, subprocess, sys

ap = argparse.ArgumentParser()
ap.add_argument("--src-root", default=os.environ.get("CORPUS_SRC") or os.path.expanduser("~/.cache/corpus-src"))
ap.add_argument("--out-dir", "--out", dest="out", required=True)
ap.add_argument("--at-tag", default="")
a = ap.parse_args()
PINNED = "v7.3"
tag = PINNED
for p in a.at_tag.split(","):
    if p.startswith("linux="):
        tag = p[6:]
pinned = tag == PINNED
root = os.path.join(a.src_root, "linux", PINNED)
ENV = dict(os.environ, GIT_NO_LAZY_FETCH="1")
errs, mount, ioc = [], {}, {}


def read(rel):
    """lines, None when the tag has no such file; error when it has it and it cannot be read"""
    if pinned:
        p = os.path.join(root, rel)
        return open(p, encoding="utf-8", errors="replace").read().split("\n") if os.path.isfile(p) else None
    r = subprocess.run(["git", "-C", root, "show", "%s:%s" % (tag, rel)], capture_output=True, env=ENV)
    if not r.returncode:
        return r.stdout.decode("utf-8", "replace").split("\n")
    t = subprocess.run(["git", "-C", root, "ls-tree", "--name-only", tag, "--", rel], capture_output=True, env=ENV)
    if t.returncode or t.stdout.strip():
        errs.append("cannot read %s at %s" % (rel, tag))
    return None


def add(rows, item, group, value, rel, line, how, notes=""):
    k = "%s|%s|%s" % (item, group, value)
    if k not in rows:
        rows[k] = (item, group, value, k, "linux:%s:%d" % (rel, line), how, " ".join(notes.split()))


def need(rows, rels):
    for rel in rels:
        L = read(rel)
        if L is not None:
            return rel, L
    if pinned:
        errs.append("missing " + rels[0])
    else:
        add(rows, rels[0], "absent", "", rels[0], 0, "table", "not present at " + tag)
    return rels[0], []


def guards(L):
    out, st = [], []
    for l in L:
        d = re.match(r"\s*#\s*(ifdef|ifndef|if|else|endif)\b\s*(.*)", l)
        if d:
            k, c = d.groups()
            if k.startswith("if"):
                st.append(("!" if k == "ifndef" else "") + c.strip())
            elif k == "endif" and st:
                st.pop()
            elif st:
                st[-1] = "!" + st[-1]
        g = [x for x in st if "CONFIG_" in x]
        out.append("only with " + " && ".join(g) if g else "")
    return out


# ---- mount options
rel, L = need(mount, ["fs/btrfs/super.c"])
G = guards(L)
tables, spec, cur, where = {}, [], None, None
for i, l in enumerate(L, 1):
    m = re.match(r"static const struct constant_table (\w+)\[\]", l)
    if m:
        cur = tables.setdefault(m.group(1), [])
        continue
    if re.search(r"fs_parameter_spec\s+\w+\[\]\s*=", l):
        where = "spec"
        continue
    if re.search(r"match_table_t\s+\w+\s*=", l):
        where = "match"
        continue
    if l.startswith("};"):
        cur = where = None
    if cur is not None:
        m = re.search(r'\{\s*"([^"]+)"\s*,', l)
        if m:
            cur.append((m.group(1), i))
    if where == "spec":
        m = re.match(r'\s*fsparam_(\w+)\(\s*"([^"]+)"\s*,\s*(\w+)(?:\s*,\s*(\w+))?', l)
        if m:
            spec.append((m.group(1), m.group(2), m.group(3), m.group(4), i))
    if where == "match":
        m = re.search(r'\{\s*(Opt_\w+)\s*,\s*"([^"]+)"', l)
        if m:
            add(mount, m.group(2), "match_table", "", rel, i, "table", m.group(1))
for typ, name, opt, table, i in spec:
    note = [opt, G[i - 1]]
    if typ.endswith("_no"):
        note.append("also no" + name)
    add(mount, name, typ, "", rel, i, "table", "; ".join(x for x in note if x))
    if table:
        if table not in tables:
            errs.append("constant table %s not found" % table)
        for v, j in tables.get(table, []):
            add(mount, name, typ, v, rel, j, "table",
                "; ".join(x for x in (table, G[i - 1], "values join with ':'" if name == "rescue" else "") if x))
if spec:
    n2 = sum(1 for l in L if re.match(r'\s*fsparam_\w+\(\s*"', l))
    if n2 != len(spec):
        errs.append("fsparam %d vs %d" % (len(spec), n2))
    levels = 0
    for i, l in enumerate(L, 1):
        m = re.search(r'btrfs_match_compress_type\(string,\s*"(\w+)",\s*(true|false)\)', l)
        if m:
            levels += 1
            for typ, name, opt, table, j in spec:
                if name.startswith("compress") and typ == "string":
                    add(mount, name, typ, m.group(1), rel, i, "define",
                        "compression type" + ("; optional :level" if m.group(2) == "true" else ""))
    if pinned and not levels:
        errs.append("no compression values")
if pinned and not spec:
    errs.append("no fsparam table")
if not pinned and not mount:
    errs.append("no mount options found at " + tag)

# ---- ioctls
rel, L = need(ioc, ["include/uapi/linux/btrfs.h", "fs/btrfs/ioctl.h"])


def joined(L):
    i = 0
    while i < len(L):
        s, j = L[i], i
        while s.endswith("\\") and j + 1 < len(L):
            j += 1
            s = s[:-1] + " " + L[j].strip()
        yield i + 1, s
        i = j + 1


nioc = 0
G = guards(L)
for i, l in joined(L):
    m = re.match(r"#define\s+(\w+)\s+(\S.*)$", l)
    if not m or m.group(1).startswith("_"):
        continue
    name, expr = m.group(1), re.sub(r"/\*.*?\*/", "", m.group(2)).strip()
    if not expr or name.endswith("_H"):
        continue
    d = re.match(r"_(IO|IOR|IOW|IOWR)\s*\(\s*(\w+)\s*,\s*(\d+)", expr)
    note = "; ".join(x for x in (expr, G[i - 1]) if x)
    if d:
        add(ioc, name, "ioctl", "%s:%s:%s" % d.groups(), rel, i, "define", note)
    elif "_IOC_" in name and "IOCTL_DEV" not in name:
        add(ioc, name, "ioctl", expr, rel, i, "define", "alias; " + note)
    else:
        add(ioc, name, "ioctl-flag", expr, rel, i, "define", note)
    nioc += 1 if name.startswith("BTRFS_IOC_") else 0
n2 = len(re.findall(r"^#define\s+BTRFS_IOC_\w+\s", "\n".join(L), re.M))
if n2 != nioc or (pinned and not nioc):
    errs.append("BTRFS_IOC_ defines %d vs %d" % (nioc, n2))

# VFS ioctls and inode flags btrfs serves
defs = {}
for f in ("include/uapi/linux/fs.h", "include/linux/fs.h", "include/uapi/linux/fsverity.h"):
    for i, l in joined(read(f) or []):
        m = re.match(r"#define\s+(FS_IOC\w*|FITRIM|FICLONE\w*|FIDEDUPERANGE|FS_\w+_FL|FS_XFLAG_\w+)\s+(.+?)\s*(/\*.*)?$", l)
        if m:
            defs.setdefault(m.group(1), (f, i, m.group(2)))
used = {}
for f in ("fs/btrfs/ioctl.c", "fs/btrfs/file.c", "fs/btrfs/inode.c", "fs/btrfs/reflink.c"):
    for i, l in enumerate(read(f) or [], 1):
        for n in re.findall(r"\b(FS_IOC\w*|FITRIM|FS_\w+_FL|FS_XFLAG_\w+)\b", l):
            if not n.startswith("BTRFS"):
                used.setdefault(n, "%s:%d" % (f, i))
        # served by the VFS through these file and inode operations
        for op, ns in (("fileattr_set", ["FS_IOC_GETFLAGS", "FS_IOC_SETFLAGS", "FS_IOC_FSGETXATTR", "FS_IOC_FSSETXATTR"]),
                       ("remap_file_range", ["FICLONE", "FICLONERANGE", "FIDEDUPERANGE"])):
            if re.search(r"\.%s\s*=" % op, l):
                for n in ns:
                    used.setdefault(n, "%s:%d" % (f, i))
for n, at in sorted(used.items()):
    if n in defs:
        f, i, expr = defs[n]
        add(ioc, n, "fs_flag" if re.search(r"_FL$|XFLAG", n) else "fs_ioc", expr, f, i, "define", "used in " + at)

# ---- sysfs
rel, L = need(ioc, ["fs/btrfs/sysfs.c"])
if L:
    G = guards(L)
    n = 0
    for i, l in joined(L):
        if l.startswith("#"):
            continue
        m = re.match(r"(?:static\s+)?BTRFS_FEAT_ATTR_(\w+)\((\w+)\s*,\s*(\w+)\)", l)
        if m:
            add(ioc, m.group(2), "sysfs-feature", m.group(1).lower() + ":" + m.group(3), rel, i, "table",
                "; ".join(x for x in ("/sys/fs/btrfs/features/" + m.group(2), G[i - 1]) if x))
            n += 1
            continue
        m = re.match(r"BTRFS_ATTR(?:_RW|_W)?\((\w*)\s*,\s*(\w+)\s*,", l)
        if m:
            add(ioc, m.group(2), "sysfs-static-feature" if m.group(1) == "static_feature" else "sysfs-attr",
                m.group(1) or "fsid", rel, i, "table", G[i - 1])
            n += 1
    n2 = sum(1 for i, l in enumerate(L) if re.match(r"(?:static\s+)?BTRFS_(?:FEAT_ATTR_\w+|ATTR|ATTR_RW|ATTR_W)\(", l)
             and not L[i - 1].endswith("\\"))
    # attributes made by a wrapper macro
    for i, l in enumerate(L, 1):
        m = re.match(r"(SPACE_INFO|QGROUP|QGROUP_RSV)_ATTR\((\w+)", l)
        if m:
            add(ioc, m.group(2), "sysfs-attr", m.group(1).lower(), rel, i, "table",
                "; ".join(x for x in ("made by %s_ATTR" % m.group(1), G[i - 1]) if x))
    if n != n2:
        errs.append("sysfs %d vs %d" % (n, n2))
    for table, item, group in (("rescue_opts", "supported_rescue_options", "sysfs-static-feature"),
                               ("btrfs_read_policy_name", "read_policy", "sysfs-attr")):
        inside, found = False, 0
        for i, l in enumerate(L, 1):
            if re.search(r"\*%s\[\]\s*=" % table, l):
                inside = True
            elif inside and l.startswith("};"):
                inside = False
            elif inside:
                for v in re.findall(r'"([\w-]+)"', l):
                    add(ioc, item, group, v, rel, i, "table", "; ".join(x for x in ("value in " + table, G[i - 1]) if x))
                    found += 1
        if pinned and not found:
            errs.append("no " + table)

os.makedirs(a.out, exist_ok=True)
for fn, rows in (("mount-options.tsv", mount), ("ioctls.tsv", ioc)):
    if not errs:
        with open(os.path.join(a.out, fn), "w", encoding="utf-8", newline="\n") as f:
            f.write("item\tgroup\tvalue\tkey\tref\thow\tnotes\n")
            for r in rows.values():
                f.write("\t".join(x.replace("\t", " ") for x in r) + "\n")
groups = {}
for r in ioc.values():
    groups[r[1]] = groups.get(r[1], 0) + 1
print("tag=%s mount=%d ioctls=%d %s selfcheck=%s" % (tag, len(mount), len(ioc), groups, "FAIL" if errs else "ok"))
for e in errs:
    print("ERROR " + e, file=sys.stderr)
sys.exit(1 if errs else 0)
