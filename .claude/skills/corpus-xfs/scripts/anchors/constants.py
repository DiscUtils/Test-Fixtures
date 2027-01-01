#!/usr/bin/env python3
"""constants.py - extract the XFS on-disk constants and enum values (anchor list "constants") into a TSV.

Run:    python -I constants.py --out OUT.tsv [--src-root DIR] [--linux-tag v7.3] [--xfsprogs-tag v7.3.0]
                               [--at-tag NAME=TAG[,NAME=TAG]]   (NAME is linux or xfsprogs-dev; a bare TAG sets linux)
Needs:  Python 3.8+, stdlib only. Trees at <src-root>/<name>/<tag> (default $CORPUS_SRC or ~/.cache/corpus-src); if that
        directory is missing, `git show <tag>:<path>` from a checkout under <src-root>/<name>/. No machine paths.
Output: TSV  item<TAB>group<TAB>value<TAB>key<TAB>ref<TAB>how<TAB>notes ; key=item|group|value, unique.
        value = the number (decimal); notes = the defining expression (+ hex). how = define | enum.
        xfsprogs groups are prefixed "xfsprogs:". Named groups (magic, sb_versionnum, features2, sb_feat_compat, ...)
        come from the NAME_RULES table; other names group by their first two underscore parts (e.g. XFS_AGF_).
        Enum members get group "enum:<enum name>" (rule group in notes).
Method: text-only (constants need no C parser): comments stripped (line numbers kept), continuations joined, object-like
        #define lines and enum bodies read; identifiers are substituted from all headers of the tree, the expression is
        evaluated as integer arithmetic. Unresolvable but constant-looking values get an empty value and notes "unresolved".
        Strings, brace tables and function-like macros are skipped (counted on stdout).
Self-check: pass 2 counts, per emitted file, object-like #define lines (non-empty body) by a raw regex and enum members by a
        different scan; both must equal pass 1. Prints both totals.
Exit:   0 ok; 1 on a missing file, parse failure or self-check mismatch.
"""
import argparse, os, re, subprocess, sys


class Fail(Exception):
    pass


class Unres(Exception):
    pass


EXCL_NEW = {"xfs_platform.h", "xfs_trans_resv.h", "xfs_trans_space.h", "xfs_errortag.h", "xfs_ondisk.h", "xfs_cksum.h"}
OLD_WHITELIST = """xfs_sb.h xfs_dinode.h xfs_log_format.h xfs_log.h xfs_da_format.h xfs_da_btree.h xfs_dir2.h xfs_dir2_sf.h
xfs_dir2_block.h xfs_dir2_data.h xfs_dir2_leaf.h xfs_dir2_node.h xfs_dir2_format.h xfs_quota.h xfs_quota_defs.h xfs_fs.h
xfs_types.h xfs_ag.h xfs_alloc_btree.h xfs_ialloc_btree.h xfs_bmap_btree.h xfs_btree.h xfs_attr_leaf.h xfs_attr_sf.h xfs_attr.h
xfs_trans.h xfs_inum.h xfs_log_recover.h xfs_rtalloc.h xfs_bmap.h xfs_format.h xfs_inode.h xfs_inode_item.h xfs_buf_item.h
xfs_extfree_item.h xfs_dir_leaf.h xfs_dir_sf.h xfs_rmap_btree.h xfs_refcount_btree.h xfs_shared.h xfs_acl.h""".split()
UAPI = [("include/uapi/linux/dqblk_xfs.h", r".*"), ("include/uapi/linux/magic.h", r".*XFS.*"),
        ("include/uapi/linux/fs.h", r"FS_XFLAG_.*")]
UAPI_OLD = [("include/linux/dqblk_xfs.h", r".*"), ("include/linux/magic.h", r".*XFS.*"), ("include/linux/fs.h", r"FS_XFLAG_.*")]
XP_FILES = ["include/xfs_multidisk.h", "include/xfs_metadump.h", "include/libxlog.h", "include/xqm.h",
            "include/xfs_fs_compat.h", "include/handle.h", "include/jdm.h"]

_RULES = [
    (r".*_MAGIC|.*_MAGIC_.*", "magic"),
    (r"XFS_SB_VERSION2_.*", "features2"),
    (r"XFS_SB_VERSION_.*", "sb_versionnum"),
    (r"XFS_SB_FEAT_COMPAT_.*", "sb_feat_compat"),
    (r"XFS_SB_FEAT_RO_COMPAT_.*", "sb_feat_ro_compat"),
    (r"XFS_SB_FEAT_INCOMPAT_LOG_.*", "sb_feat_incompat_log"),
    (r"XFS_SB_FEAT_INCOMPAT_.*", "sb_feat_incompat"),
    (r"XFS_DINODE_FMT_.*", "di_format"),
    (r"XFS_DIFLAG2_.*", "di_flags2"),
    (r"XFS_DIFLAG_.*", "di_flags"),
    (r"XFS_DIR3_FT_.*", "dir3_ftype"),
    (r"XFS_ATTR3?_.*", "attr_flags"),
    (r"XFS_[UGPO]QUOTA_.*|XFS_ALL_QUOTA_.*|XFS_.*QUOTA_(?:ACCT|ENFD|CHKD|ACTIVE|FLAGS|MASK).*", "sb_qflags"),
    (r"XFS_DQTYPE_.*", "dqtype"),
    (r"XFS_DQ_.*", "dquot_flags"),
    (r"XFS_LI_.*", "log_item_type"),
    (r"XLOG_.*", "log"),
    (r"XFS_TRANS_.*", "trans"),
    (r"XFS_RMAP_OWN_.*", "rmap_owner"),
    (r"XFS_RMAP_.*", "rmap"),
    (r"XFS_REFC_DOMAIN_.*|XFS_REFC_COW_START", "refcount_domain"),
    (r"XFS_EXT_.*|XFS_EXTFREE_.*", "extent_state"),
    (r"XFS_METAFILE_.*", "metadir_type"),
    (r"XFS_RTG.*", "rtgroup"),
    (r"XFS_ZONE.*", "zoned"),
    (r"XFS_SICK_.*", "sick"),
    (r"XFS_BTREE_.*", "btree_flags"),
]
RULES = [(re.compile(p + r"$"), g) for p, g in _RULES]


def group_of(name):
    for rx, g in RULES:
        if rx.match(name):
            return g
    parts = name.split("_")
    return "_".join(parts[:2]) + "_" if len(parts) > 2 else "other"


class Tree:
    def __init__(self, src_root, name, tag):
        self.name, self.tag = name, tag
        self.dir = os.path.join(src_root, name, tag)
        self.git = None
        if not os.path.isdir(self.dir):
            base = os.path.join(src_root, name)
            cands = [base] + ([os.path.join(base, d) for d in sorted(os.listdir(base))] if os.path.isdir(base) else [])
            for c in cands:
                if os.path.exists(os.path.join(c, ".git")):
                    self.git = c
                    break
            if not self.git:
                raise Fail("tree %s@%s not cached and no git checkout under %s" % (name, tag, base))

    def _git(self, *a):
        r = subprocess.run(["git", "-C", self.git] + list(a), capture_output=True, timeout=60)
        if r.returncode:
            raise Fail("git %s failed: %s" % (" ".join(a), r.stderr.decode()[:200]))
        return r.stdout.decode("utf-8", "replace")

    def read(self, path):
        if self.git:
            return self._git("show", "%s:%s" % (self.tag, path))
        p = os.path.join(self.dir, path)
        if not os.path.isfile(p):
            raise Fail("missing %s:%s@%s" % (self.name, path, self.tag))
        with open(p, encoding="utf-8", errors="replace") as f:
            return f.read()

    def exists(self, path):
        try:
            self.read(path)
            return True
        except Fail:
            return False

    def ls(self, d):
        if self.git:
            try:
                return [l.split("/")[-1] for l in self._git("ls-tree", "--name-only", "%s:%s/" % (self.tag, d)).split("\n") if l]
            except Fail:
                return []
        p = os.path.join(self.dir, d)
        return sorted(os.listdir(p)) if os.path.isdir(p) else []


def strip_comments(t):
    def rep(m):
        return "".join("\n" if c == "\n" else " " for c in m.group(0))
    t = re.sub(r"/\*.*?\*/", rep, t, flags=re.S)
    return re.sub(r"//[^\n]*", "", t)


def logical_lines(t):
    out, cur, start = [], "", 0
    for i, l in enumerate(t.split("\n"), 1):
        if not cur:
            start = i
        if l.endswith("\\"):
            cur += l[:-1] + " "
            continue
        out.append((start, cur + l))
        cur = ""
    return out


DEF_RX = re.compile(r"^\s*#\s*define\s+([A-Za-z_]\w*)(\(?)(.*)$")


def parse_defines(text):
    """-> (list of (line, name, expr) object-like, count of function-like)"""
    ds, fn = [], 0
    for ln, l in logical_lines(strip_comments(text)):
        m = DEF_RX.match(l)
        if not m:
            continue
        if m.group(2) == "(":
            fn += 1
            continue
        ds.append((ln, m.group(1), m.group(3).strip()))
    return ds, fn


ENUM_RX = re.compile(r"(?:^|\btypedef\s+)[ \t]*enum\s*(\w+)?\s*\{([^}]*)\}", re.S | re.M)


def parse_enums(text):
    """-> list of (line, enum name, member, expr|None), members of one enum are consecutive."""
    t = strip_comments(text)
    res = []
    for m in ENUM_RX.finditer(t):
        pos = m.start(2)
        first = True
        for item in m.group(2).split(","):
            s = item.strip()
            lead = len(item) - len(item.lstrip())
            lnum = t.count("\n", 0, pos + lead) + 1
            pos += len(item) + 1
            if not s:
                continue
            mm = re.match(r"([A-Za-z_]\w*)\s*(?:=\s*(.*))?$", s, re.S)
            if not mm:
                raise Fail("enum member not understood: %r" % s[:60])
            res.append((lnum, m.group(1) or "", mm.group(1), (mm.group(2) or "").strip() or None, first))
            first = False
    return res


NUM_SUF = re.compile(r"\b(0[xX][0-9a-fA-F]+|\d+)([uUlL]+)\b")
TOK = re.compile(r"0[xX][0-9a-fA-F]+|\b[A-Za-z_]\w*\b")


def evaluate(expr, defs, depth=0, seen=()):
    if depth > 25:
        raise Unres("depth")
    e = expr
    if re.search(r'["{}\\?]|\bsizeof\b', e):
        raise Unres("not a plain integer expression")
    wide = bool(re.search(r"\d[uU]?[lL][lL]\b|\d[lL][uU]?\b|\d[uU][lL]", e))
    e = NUM_SUF.sub(lambda m: m.group(1), e)
    e = re.sub(r"\b(?:__)?(?:constant_)?(?:cpu_to_be|cpu_to_le|be|le)(?:16|32|64)\s*\(", "(", e)
    e = re.sub(r"\b(?:__)?BIT(?:_ULL)?\s*\(", "_bit(", e)

    def sub(m):
        n = m.group(0)
        if n[:2].lower() == "0x" or n == "_bit":
            return n
        if n in defs:
            if n in seen:
                raise Unres("cycle " + n)
            v = defs[n]
            if isinstance(v, int):
                return "(%d)" % v
            return "(%d)" % evaluate(v, defs, depth + 1, seen + (n,))[0]
        return n
    e = TOK.sub(sub, e)
    for _ in range(4):
        e2 = re.sub(r"\(\s*(?:(?:unsigned|signed|struct|const)\s+)*(?!_bit\b)[A-Za-z_]\w*(?:\s+(?:int|long|char|short))*\s*\**\s*\)", " ", e)
        if e2 == e:
            break
        e = e2
    left = re.sub(r"0[xX][0-9a-fA-F]+|\b_bit\b", "", e)
    m = re.search(r"[A-Za-z_]\w*", left)
    if m:
        raise Unres("identifier " + m.group(0))
    e = e.replace("/", "//")
    try:
        v = eval(e, {"__builtins__": {}}, {"_bit": lambda n: 1 << n})
    except Exception as ex:
        raise Unres("eval: %s" % ex)
    if not isinstance(v, int) or isinstance(v, bool):
        raise Unres("non-integer")
    if v < 0:
        v += (1 << 64) if wide else (1 << 32)
    return v, wide


def constantish(expr):
    return (bool(expr) and not re.search(r'["{}\\;]', expr) and not re.search(r"\b(?:return|do|if|struct|sizeof)\b", expr)
            and not re.search(r"\b[A-Za-z_]\w*\s*\(", expr))


def build_defs(tree, paths):
    # generic kernel constants that the headers use but do not define
    defs = {"S32_MIN": -2147483648, "S32_MAX": 2147483647, "U32_MAX": 4294967295, "S64_MAX": (1 << 63) - 1,
            "S64_MIN": -(1 << 63), "U64_MAX": (1 << 64) - 1, "NSEC_PER_SEC": 1000000000, "NBBY": 8}
    for p in paths:
        try:
            t = tree.read(p)
        except Fail:
            continue
        for ln, n, ex in parse_defines(t)[0]:
            if ex and n not in defs:
                defs[n] = ex
        prev = None
        for ln, en, n, ex, first in parse_enums(t):
            if n not in defs:
                defs[n] = ex if ex is not None else ("0" if first or prev is None else "(%s) + 1" % prev)
            prev = n
    return defs


class Out:
    def __init__(self):
        self.rows = {}
        self.stats = dict(num=0, enum=0, unres=0, skipped=0, func=0, empty=0)
        self.checks = []

    def add(self, tree, prefix, path, ln, name, group, value, how, notes):
        g = prefix + group
        key = "%s|%s|%s" % (name, g, value)
        if key in self.rows:
            return
        self.rows[key] = (name, g, value, key, "%s:%s:%d" % (tree.name, path, ln), how, notes)


def extract_file(tree, prefix, path, namefilter, defs, out):
    text = tree.read(path)
    ds, fn = parse_defines(text)
    out.stats["func"] += fn
    nf = re.compile(namefilter)
    p1d = 0
    for ln, n, ex in ds:
        if not nf.fullmatch(n):
            continue
        if not ex:
            out.stats["empty"] += 1
            continue
        p1d += 1
        try:
            v, _ = evaluate(ex, defs)
            out.add(tree, prefix, path, ln, n, group_of(n), str(v), "define", "%s = %s (0x%x)" % (n, ex, v))
            out.stats["num"] += 1
        except Unres as u:
            if constantish(ex):
                out.add(tree, prefix, path, ln, n, group_of(n), "", "define", "unresolved (%s): %s" % (u, ex))
                out.stats["unres"] += 1
            else:
                out.stats["skipped"] += 1
    local = dict(defs)
    nxt = 0
    p1e = 0
    for ln, en, n, ex, first in parse_enums(text):
        if first:
            nxt = 0
        if not nf.fullmatch(n):
            nxt += 1
            continue
        p1e += 1
        grp = "enum:" + (en or os.path.basename(path))
        try:
            v = evaluate(ex, local)[0] if ex is not None else nxt
            nxt = v + 1
            local[n] = v
            out.add(tree, prefix, path, ln, n, grp, str(v), "enum",
                    "%s%s; rule group %s" % (n, " = " + ex if ex else " (implicit)", group_of(n)))
            out.stats["enum"] += 1
        except Unres as u:
            nxt += 1
            out.add(tree, prefix, path, ln, n, grp, "", "enum", "unresolved (%s): %s" % (u, ex))
            out.stats["unres"] += 1
    out.checks.append((path, p1d, p1e, text, namefilter))


def second_count(text, namefilter):
    nf = re.compile(namefilter)
    nd = 0
    for m in re.finditer(r"^[ \t]*#[ \t]*define[ \t]+([A-Za-z_]\w*)(?![\w(])", text, re.M):
        if not nf.fullmatch(m.group(1)):
            continue
        le = text.find("\n", m.end())
        rest = text[m.end(): le if le >= 0 else None]
        if rest.rstrip().endswith("\\"):
            nd += 1  # continued line: the body follows
            continue
        rest = re.sub(r"/\*.*", "", rest)
        rest = re.sub(r"//.*", "", rest).strip()
        if rest:  # a lone backslash counts too: the body is on the next line
            nd += 1  # a lone backslash continuation counts: body on the next line
    ne = 0
    for m in re.finditer(r"(?:^|\btypedef\s+)[ \t]*enum\b[^{;()]*\{(.*?)\}", re.sub(r"/\*.*?\*/", "", text, flags=re.S), re.S | re.M):
        for part in re.sub(r"//[^\n]*", "", m.group(1)).split(","):
            mm = re.match(r"\s*([A-Za-z_]\w*)", part)
            if mm and nf.fullmatch(mm.group(1)):
                ne += 1
    return nd, ne


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--src-root", default=os.environ.get("CORPUS_SRC") or os.path.join(os.path.expanduser("~"), ".cache", "corpus-src"))
    ap.add_argument("--linux-tag", default="v7.3")
    ap.add_argument("--xfsprogs-tag", default="v7.3.0")
    ap.add_argument("--at-tag", default="")
    a = ap.parse_args()
    tags = {"linux": a.linux_tag, "xfsprogs-dev": a.xfsprogs_tag}
    for part in filter(None, a.at_tag.split(",")):
        if "=" in part:
            k, v = part.split("=", 1)
            tags[k] = v
        else:
            tags["linux"] = part
    out = Out()
    lt = Tree(a.src_root, "linux", tags["linux"])
    if lt.ls("fs/xfs/libxfs"):
        base = "fs/xfs/libxfs"
        emit = [(base + "/" + h, r".*") for h in lt.ls(base) if h.endswith(".h") and h not in EXCL_NEW]
        maps = [base + "/" + h for h in lt.ls(base) if h.endswith(".h")] + ["fs/xfs/" + h for h in lt.ls("fs/xfs") if h.endswith(".h")]
        uapi = UAPI
    else:
        flat = lt.ls("fs/xfs")
        if not flat:
            raise Fail("linux@%s has no fs/xfs (tree not cached or xfs absent)" % tags["linux"])
        emit = [("fs/xfs/" + h, r".*") for h in OLD_WHITELIST if h in flat]
        maps = ["fs/xfs/" + h for h in flat if h.endswith(".h")]
        # include/uapi/linux/ (v3.7 and later) or include/linux/ before it
        uapi = [n if lt.exists(n[0]) else o for n, o in zip(UAPI, UAPI_OLD)]
    if not emit:
        raise Fail("no linux xfs headers found")
    for p, f in uapi:
        if lt.exists(p):
            emit.append((p, f))
            maps.append(p)
        elif tags["linux"] == a.linux_tag:
            raise Fail("missing required " + p)
    ldefs = build_defs(lt, maps)
    for p, f in emit:
        extract_file(lt, "", p, f, ldefs, out)
    xt = Tree(a.src_root, "xfsprogs-dev", tags["xfsprogs-dev"])
    xmap = ["libxfs/" + h for h in xt.ls("libxfs") if h.endswith(".h")] + ["include/" + h for h in xt.ls("include") if h.endswith(".h")]
    xdefs = build_defs(xt, xmap)
    for p in XP_FILES:
        if not xt.exists(p):
            if tags["xfsprogs-dev"] == a.xfsprogs_tag:
                raise Fail("missing required xfsprogs-dev:" + p)
            continue
        extract_file(xt, "xfsprogs:", p, r".*", xdefs, out)
    bad, t1, t2 = 0, 0, 0
    for path, p1d, p1e, text, nfp in out.checks:
        n2d, n2e = second_count(text, nfp)
        t1 += p1d + p1e
        t2 += n2d + n2e
        if (p1d, p1e) != (n2d, n2e):
            bad += 1
            print("SELFCHECK MISMATCH %s defines %d vs %d enums %d vs %d" % (path, p1d, n2d, p1e, n2e))
    order = sorted(out.rows.values(), key=lambda r: (r[1], r[4], r[0]))
    with open(a.out, "w", encoding="utf-8", newline="\n") as f:
        f.write("item\tgroup\tvalue\tkey\tref\thow\tnotes\n")
        for r in order:
            f.write("\t".join(x.replace("\t", " ") for x in r) + "\n")
    print("rows=%d files=%d %s; selfcheck pass1=%d pass2=%d mismatches=%d" % (
        len(out.rows), len(out.checks), " ".join("%s=%d" % kv for kv in out.stats.items()), t1, t2, bad))
    return 1 if bad else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Fail as e:
        print("FAIL:", e)
        sys.exit(1)
