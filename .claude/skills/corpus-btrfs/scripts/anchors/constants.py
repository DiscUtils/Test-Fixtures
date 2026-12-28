#!/usr/bin/env python3
"""constants.py - extract the Btrfs on-disk constants and enum values (anchor list "constants") into a TSV.

Run:    python -I constants.py --out OUT.tsv [--src-root DIR] [--at-tag NAME=TAG[,NAME=TAG]]
        (NAME is linux or btrfs-progs; a bare TAG sets linux)
Needs:  Python 3.8+, stdlib only; git when a tag is not a cached directory or a path moved. Trees at
        <src-root>/<name>/<tag> (default $CORPUS_SRC or ~/.cache/corpus-src), else `git show <tag>:<path>`.
Output: TSV item/group/value/key/ref/how/notes; key=item|group|value, unique; value decimal; notes = defining
        expression (+ hex); how = define | enum. btrfs-progs rows (names the kernel rows do not have) have group
        prefix "btrfs-progs:".
Method: text only (constants need no C parser): comments stripped, continuations joined, object-like #define lines and
        enum bodies read, identifiers substituted from all btrfs headers, the expression evaluated as integer
        arithmetic. Which names are on-disk is the per-file name filter below (in-memory flags, ioctl numbers and the
        send stream are left out). Function-like macros, strings and sizeof/offsetof bodies are skipped.
        Super block mirror offsets are derived from btrfs_sb_offset() (SZ_16K << (BTRFS_SUPER_MIRROR_SHIFT * n)).
        REQUIRED_FROM: at the pinned tags every input file must exist and every filter must give a row; at other tags a
        missing file gives one "not present at <tag>" row, and before include/uapi/linux/btrfs_tree.h the kernel
        constants are read from fs/btrfs/*.h.
Self-check: a second scan per file (raw regex for #define lines, separate enum scan) must equal pass 1.
Exit:   0 ok; 1 on a missing file, unresolved value at the pinned tags, parse failure or self-check mismatch.
"""
import argparse, os, re, subprocess, sys

PINNED = {"linux": "v7.3", "btrfs-progs": "v7.3"}


class Fail(Exception):
    pass


class Unres(Exception):
    pass


ALL = r"BTRFS_\w+|_BTRFS\w+|__BTRFS\w+"
TREE_H = "include/uapi/linux/btrfs_tree.h"
LINUX = [
    (TREE_H, r"(?!_BTRFS_CTREE_H_)\w+"),
    ("include/uapi/linux/btrfs.h",
     r"BTRFS_(FSID_SIZE|UUID_SIZE|LABEL_SIZE|SUBVOL_NAME_MAX|DEVICE_PATH_NAME_MAX|FEATURE_\w+|BALANCE_(DATA|SYSTEM|"
     r"METADATA|TYPE_MASK|FORCE|RESUME|ARGS_\w+)|QGROUP_LIMIT_\w+|DEV_STAT_(?!RESET)\w+)"),
    ("include/uapi/linux/magic.h", r"BTRFS_\w+"),
    ("fs/btrfs/fs.h",
     r"BTRFS_(MIN_BLOCKSIZE|MAX_BLOCKSIZE|MAX_EXTENT_SIZE|OLDEST_GENERATION|EMPTY_DIR_SIZE|SUPER_INFO_\w+|"
     r"DEVICE_RANGE_RESERVED|FEATURE_\w+|DEFAULT_MAX_INLINE|COMPRESS_(NONE|ZLIB|LZO|ZSTD)|NR_COMPRESS_TYPES)"),
    ("fs/btrfs/disk-io.h", r"BTRFS_(SUPER_MIRROR_\w+|BDEV_BLOCKSIZE)"),
    ("fs/btrfs/disk-io.c", r"BTRFS_SUPER_FLAG_SUPP"),
    ("fs/btrfs/volumes.h",
     r"BTRFS_(MAX_DATA_CHUNK_SIZE|STRIPE_LEN\w*|RAID1_MAX_MIRRORS|MAX_DEVS_SYS_CHUNK|RAID_\w+|NR_RAID_TYPES)"),
    ("fs/btrfs/volumes.c", r"BTRFS_BLOCK_GROUP_STRIPE_MASK"),
    ("fs/btrfs/raid56.h", r"RAID5_P_STRIPE|RAID6_Q_STRIPE"),
    ("fs/btrfs/raid-stripe-tree.h", r"BTRFS_RST_SUPP_BLOCK_GROUP_MASK"),
    ("fs/btrfs/btrfs_inode.h", r"BTRFS_DIR_START_INDEX"),
    ("fs/btrfs/compression.h", r"BTRFS_(MAX_COMPRESSED|MAX_UNCOMPRESSED|COMPRESSION_CHUNK_SIZE)"),
    ("fs/btrfs/lzo.c", r"LZO_LEN"),
    ("fs/btrfs/zstd.c", r"ZSTD_BTRFS_MAX_(WINDOWLOG|INPUT)"),
    ("fs/btrfs/free-space-tree.h", r"BTRFS_FREE_SPACE_BITMAP_\w+"),
    ("fs/btrfs/verity.c", r"MERKLE_START_ALIGN"),
    ("fs/btrfs/zoned.c", r"BTRFS_(SB_LOG_\w+|NR_SB_LOG_ZONES|MAX_ZONE_SIZE|MIN_ZONE_SIZE)"),
]
# layout before the uapi header: everything BTRFS_ in these, those that exist
OLD_LINUX = [("fs/btrfs/" + f, ALL) for f in ("ctree.h", "disk-io.h", "volumes.h", "compression.h", "btrfs_inode.h")]
PROGS = [
    ("kernel-shared/uapi/btrfs_tree.h", r"(?!_+BTRFS_CTREE_H_)\w+"),
    ("kernel-shared/uapi/btrfs.h", r"BTRFS_FEATURE_\w+"),
    ("kernel-shared/ctree.h",
     r"BTRFS_(MAGIC_TEMPORARY|MAX_MIRRORS|BLOCK_RESERVED_1M_FOR_SUPER|CSUM_ITEM_KEY|EXTENT_REF_V0_KEY)"),
    ("common/fsfeatures.h", r"BTRFS_MKFS_DEFAULT_NODE_SIZE"),
]
OLD_PROGS = [("ctree.h", ALL), ("disk-io.h", ALL), ("volumes.h", ALL)]

RULES = [(re.compile(p), g) for p, g in [
    (r"BTRFS_(SUPER_)?MAGIC.*|BTRFS_\w*TEST_MAGIC", "magic"),
    (r"BTRFS_\w+_KEY|BTRFS_UUID_KEY_\w+", "key_type"),
    (r"BTRFS_\w+_OBJECTIDS?", "objectid"),
    (r"BTRFS_FEATURE_INCOMPAT_.*", "feature_incompat"),
    (r"BTRFS_FEATURE_COMPAT_RO_.*", "feature_compat_ro"),
    (r"BTRFS_FEATURE_COMPAT_.*", "feature_compat"),
    (r"BTRFS_SUPER_FLAG_.*", "super_flags"),
    (r"BTRFS_(HEADER_FLAG|BACKREF_REV|\w*BACKREF_REV).*|BTRFS_(MIXED|SIMPLE)_BACKREF_REV", "header_flags"),
    (r"BTRFS_(BLOCK_GROUP|AVAIL_ALLOC|SPACE_INFO)_.*|BTRFS_EXTENDED_PROFILE_MASK|BTRFS_NR_BLOCK_GROUP_TYPES", "block_group"),
    (r"BTRFS_(EXTENT_FLAG|BLOCK_FLAG)_.*", "extent_flags"),
    (r"BTRFS_FILE_EXTENT_.*|BTRFS_NR_FILE_EXTENT_TYPES", "file_extent_type"),
    (r"BTRFS_(COMPRESS_|NR_COMPRESS|MAX_(UN)?COMPRESSED|COMPRESSION_).*|LZO_LEN|ZSTD_BTRFS_.*", "compression"),
    (r"BTRFS_(ENCRYPTION_|NR_ENCRYPTION).*", "encryption"),
    (r"BTRFS_CSUM_TYPE_.*", "csum_type"),
    (r"BTRFS_(INODE_ROOT_ITEM)_.*", "inode_flags"),
    (r"BTRFS_INODE_RO_.*", "inode_ro_flags"),
    (r"BTRFS_INODE_.*", "inode_flags"),
    (r"BTRFS_FT_.*", "dir_ftype"),
    (r"BTRFS_ROOT_SUBVOL_.*", "root_item_flags"),
    (r"BTRFS_QGROUP_(STATUS|LIMIT)_.*|BTRFS_QGROUP_LEVEL_.*", "qgroup"),
    (r"BTRFS_BALANCE_.*", "balance_flags"),
    (r"BTRFS_FREE_SPACE_.*", "free_space"),
    (r"BTRFS_(DEV_REPLACE|IOCTL_DEV_REPLACE).*", "dev_replace"),
    (r"BTRFS_DEV_STAT_.*", "dev_stats"),
    (r"BTRFS_(RAID\w*|NR_RAID_TYPES|STRIPE_LEN\w*|RST_.*|NR_RAID.*)|RAID[56]_.*", "raid"),
    (r"BTRFS_(SUPER_INFO|SUPER_MIRROR|SB_LOG|NR_SB_LOG).*", "super_location"),
]]


def group_of(name):
    for rx, g in RULES:
        if rx.fullmatch(name):
            return g
    return "limits_and_sizes"


class Tree:
    """A file of <name>@<tag>: the cached directory if it has it (tag directories may be sparse checkouts), else
    `git show` from any checkout under <src-root>/<name> that has the objects. Nothing is fetched."""
    def __init__(self, src_root, name, tag):
        self.name, self.tag = name, tag
        base = os.path.join(src_root, name)
        self.dir = os.path.join(base, tag)
        if not os.path.isdir(base):
            raise Fail("no sources under " + base)
        cands = [self.dir, base] + [os.path.join(base, d) for d in sorted(os.listdir(base), reverse=True)]
        self.gits = []
        for c in cands:
            if c not in self.gits and os.path.exists(os.path.join(c, ".git")):
                self.gits.append(c)
        if not os.path.isdir(self.dir) and not any(self._git(c, "rev-parse", "-q", "--verify", tag + "^{commit}")[0] == 0
                                                   for c in self.gits):
            raise Fail("tree %s@%s not cached and no git checkout under %s has it" % (name, tag, base))

    def _git(self, repo, *a):
        r = subprocess.run(["git", "-C", repo] + list(a), capture_output=True, timeout=120,
                           env=dict(os.environ, GIT_NO_LAZY_FETCH="1"))
        return r.returncode, r.stdout

    def read(self, path):
        """-> text, or None when the file does not exist at this tag"""
        p = os.path.join(self.dir, path)
        if os.path.isfile(p):
            with open(p, encoding="utf-8", errors="replace") as f:
                return f.read()
        listed = False
        for c in self.gits:
            code, out = self._git(c, "ls-tree", "--name-only", self.tag, "--", path)
            if code:
                continue
            if not out.strip():
                return None
            listed = True
            code, out = self._git(c, "show", "%s:%s" % (self.tag, path))
            if not code:
                return out.decode("utf-8", "replace")
        if listed:
            raise Fail("%s:%s@%s exists but its content is in no local checkout" % (self.name, path, self.tag))
        if not self.gits or not os.path.isdir(self.dir):
            raise Fail("cannot tell whether %s:%s@%s exists" % (self.name, path, self.tag))
        return None


def strip_comments(t):
    t = re.sub(r"/\*.*?\*/", lambda m: "".join("\n" if c == "\n" else " " for c in m.group(0)), t, flags=re.S)
    return re.sub(r"//[^\n]*", "", t)


def parse_defines(text):
    out, cur, start = [], "", 0
    for i, l in enumerate(strip_comments(text).split("\n"), 1):
        if not cur:
            start = i
        if l.endswith("\\"):
            cur += l[:-1] + " "
            continue
        m = re.match(r"\s*#\s*define\s+([A-Za-z_]\w*)(\(?)(.*)$", cur + l)
        cur = ""
        if m and m.group(2) != "(":
            out.append((start, m.group(1), " ".join(m.group(3).split())))
    return out


def parse_enums(text):
    """-> list of (line, member, expr|None, first_of_enum, enum name)"""
    t = strip_comments(text)
    res = []
    for m in re.finditer(r"\benum\s*(\w+)?\s*\{([^{}]*)\}", t):
        pos, first = m.start(2), True
        body = re.sub(r"^[ \t]*#[^\n]*", lambda x: " " * len(x.group(0)), m.group(2), flags=re.M)
        for item in body.split(","):
            s = item.strip()
            line = t.count("\n", 0, pos + len(item) - len(item.lstrip())) + 1
            pos += len(item) + 1
            if not s:
                continue
            mm = re.match(r"([A-Za-z_]\w*)\s*(?:=\s*(.*))?$", s, re.S)
            if not mm:
                if re.match(r"ENUM_BIT\(", s):
                    continue  # in-memory bit enums
                raise Fail("enum member not understood: %r" % s[:60])
            res.append((line, mm.group(1), " ".join(mm.group(2).split()) if mm.group(2) else None, first, m.group(1) or ""))
            first = False
    return res


TOK = re.compile(r"0[xX][0-9a-fA-F]+|\b[A-Za-z_]\w*\b")


def evaluate(expr, defs, depth=0, seen=()):
    if depth > 25:
        raise Unres("depth")
    if re.search(r'["{}\\?;]|\b(?:sizeof|offsetof)\b', expr):
        raise Unres("not a plain integer expression")
    wide = bool(re.search(r"\d[uU]?(?:ll|LL)|\bu64\b|_ULL\b", expr))
    e = re.sub(r"\b(0[xX][0-9a-fA-F]+|\d+)[uUlL]+\b", r"\1", expr)
    e = re.sub(r"\b(?:__)?BIT(?:_ULL)?\s*\(", "_bit(", e)
    e = re.sub(r"\bilog2\s*\(", "_ilog2(", e)
    e = re.sub(r"\bBTRFS_BG_FLAG_TO_INDEX\s*\(", "_idx(", e)

    def sub(m):
        n = m.group(0)
        if n[:2].lower() == "0x" or n in ("_bit", "_ilog2", "_idx") or n not in defs:
            return n
        if n in seen:
            raise Unres("cycle " + n)
        v, w = evaluate(defs[n], defs, depth + 1, seen + (n,))
        nonlocal wide
        wide = wide or w
        return "(%d)" % v
    e = TOK.sub(sub, e)
    e = re.sub(r"\(\s*(?:u8|u16|u32|u64|__u32|__u64|int|long|unsigned(?:\s+long(?:\s+long)?)?|size_t)\s*\)", "", e)
    m = re.search(r"[A-Za-z_]\w*", re.sub(r"0[xX][0-9a-fA-F]+|\b(?:_bit|_ilog2|_idx)\b", "", e))
    if m:
        raise Unres("identifier " + m.group(0))
    try:
        v = eval(e.replace("/", "//"), {"__builtins__": {}}, {"_bit": lambda n: 1 << n, "_ilog2": lambda n: n.bit_length() - 1,
                                             "_idx": lambda n: (n >> 2).bit_length() - 1})
    except Exception as ex:
        raise Unres("eval: %s" % ex)
    if not isinstance(v, int):
        raise Unres("non-integer")
    if v < 0:
        v += (1 << 64) if wide else (1 << 32)
    return v, wide


def base_defs():
    d = {}
    for i, u in enumerate("KMG", 1):
        for s in (1, 2, 4, 8, 16, 32, 64, 128, 256, 512):
            d["SZ_%d%s" % (s, u)] = str(s << (10 * i))
    d.update({"BITS_PER_BYTE": "8", "U32_MAX": "4294967295", "U64_MAX": str((1 << 64) - 1) + "ULL"})
    return d


def build_defs(tree, paths):
    defs = base_defs()
    for p in paths:
        t = tree.read(p)
        if t is None:
            continue
        for _, n, ex in parse_defines(t):
            if ex:
                defs.setdefault(n, ex)
        prev = None
        for _, n, ex, first, _e in parse_enums(t):
            defs.setdefault(n, ex if ex is not None else ("0" if first else "(%s) + 1" % prev))
            prev = n
    return defs


def second_count(text, nf):
    nd = ne = 0
    for m in re.finditer(r"^[ \t]*#[ \t]*define[ \t]+([A-Za-z_]\w*)(?![\w(])([^\n]*)", text, re.M):
        if nf.fullmatch(m.group(1)) and re.sub(r"/[/*].*", "", m.group(2)).strip():
            nd += 1
    clean = re.sub(r"^[ \t]*#[^\n]*", "", re.sub(r"/\*.*?\*/|//[^\n]*", "", text, flags=re.S), flags=re.M)
    for chunk in clean.split("enum")[1:]:
        mm = re.match(r"\s*\w*\s*\{([^{}]*)\}", chunk)
        if mm:
            ne += sum(1 for p in mm.group(1).split(",")
                      if (w := re.match(r"\s*([A-Za-z_]\w*)(?![\w(])", p)) and nf.fullmatch(w.group(1)))
    return nd, ne


class Out:
    def __init__(self):
        self.rows, self.checks, self.skipped, self.unres = {}, [], [], []

    def add(self, name, group, value, ref, how, notes):
        key = "%s|%s|%s" % (name, group, value)
        self.rows.setdefault(key, (name, group, value, key, ref, how, notes))


def extract(tree, path, text, flt, defs, out, prefix="", exclude=()):
    nf = re.compile(flt)
    nd = ne = 0

    def emit(name, value, line, how, notes):
        if name not in exclude:
            out.add(name, prefix + group_of(name), str(value), "%s:%s:%d" % (tree.name, path, line), how, notes)

    for line, n, ex in parse_defines(text):
        if not ex or not nf.fullmatch(n):
            continue
        nd += 1
        try:
            v = evaluate(ex, defs)[0]
            emit(n, v, line, "define", "%s = %s (0x%x)" % (n, ex, v))
        except Unres as u:
            if re.search(r'["{}]|\b(?:sizeof|offsetof|static_assert)\b|^[a-z_]+$', ex):
                out.skipped.append(n)
            else:
                out.unres.append("%s (%s)" % (n, u))
    local, nxt = dict(defs), 0
    for line, n, ex, first, en in parse_enums(text):
        if first:
            nxt = 0
        v = nxt
        try:
            if ex is not None:
                v = evaluate(ex, local)[0]
        except Unres as u:
            if nf.fullmatch(n):
                out.unres.append("%s (%s)" % (n, u))
        nxt = v + 1
        local[n] = str(v)
        if nf.fullmatch(n):
            ne += 1
            emit(n, v, line, "enum", "%s%s; enum %s (0x%x)" % (n, " = " + ex if ex else " (implicit)", en or "(anonymous)", v))
    out.checks.append((tree.name, path, nd, ne, text, nf))


def not_present(out, tree, path, prefix=""):
    out.add(path, prefix + "missing", "", "%s:%s:0" % (tree.name, path), "define", "not present at %s" % tree.tag)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--src-root", default=os.environ.get("CORPUS_SRC") or os.path.join(os.path.expanduser("~"), ".cache", "corpus-src"))
    ap.add_argument("--at-tag", default="")
    a = ap.parse_args()
    tags = dict(PINNED)
    for part in filter(None, a.at_tag.split(",")):
        k, _, v = part.rpartition("=")
        if (k or "linux") not in tags:
            raise Fail("unknown source " + k)
        tags[k or "linux"] = v
    out = Out()

    lt = Tree(a.src_root, "linux", tags["linux"])
    pinned = lt.tag == PINNED["linux"]
    files = [(p, f, lt.read(p)) for p, f in LINUX]
    if files[0][2] is None:
        if pinned:
            raise Fail("missing required " + TREE_H)
        not_present(out, lt, TREE_H)
        files = [(p, f, lt.read(p)) for p, f in OLD_LINUX] + [x for x in files[1:] if x[0] not in [p for p, _ in OLD_LINUX]]
        if files[0][2] is None:
            raise Fail("neither btrfs_tree.h nor fs/btrfs/ctree.h at " + lt.tag)
    defs = build_defs(lt, [p for p, _, _ in files])
    for p, f, t in files:
        if t is None:
            if pinned:
                raise Fail("missing required linux:" + p)
            not_present(out, lt, p)
            continue
        before = len(out.rows)
        extract(lt, p, t, f, defs, out)
        if pinned and len(out.rows) == before:
            raise Fail("no rows from linux:" + p)
    if pinned:
        sh = lt.read("fs/btrfs/disk-io.h")
        m = re.search(r"btrfs_sb_offset\(int mirror\)\s*\{\s*u64 start = SZ_16K;", sh)
        if not m or "start << (BTRFS_SUPER_MIRROR_SHIFT * mirror)" not in sh:
            raise Fail("btrfs_sb_offset changed")
        line = sh.count("\n", 0, m.start()) + 1
        shift, count = evaluate("BTRFS_SUPER_MIRROR_SHIFT", defs)[0], evaluate("BTRFS_SUPER_MIRROR_MAX", defs)[0]
        for i in range(count):
            v = (16384 << (shift * i)) if i else evaluate("BTRFS_SUPER_INFO_OFFSET", defs)[0]
            out.add("BTRFS_SUPER_MIRROR_OFFSET_%d" % i, "super_location", str(v), "linux:fs/btrfs/disk-io.h:%d" % line,
                    "define", "derived: btrfs_sb_offset(%d) (0x%x)" % (i, v))

    kernel_names = {r[0] for r in out.rows.values()}
    pt = Tree(a.src_root, "btrfs-progs", tags["btrfs-progs"])
    pinned_p = pt.tag == PINNED["btrfs-progs"]
    pfiles = [(p, f, pt.read(p)) for p, f in PROGS]
    if pfiles[0][2] is None and not pinned_p:
        not_present(out, pt, PROGS[0][0], "btrfs-progs:")
        pfiles = [(p, f, pt.read(p)) for p, f in OLD_PROGS]
        if pfiles[0][2] is None:
            raise Fail("no btrfs-progs headers at " + pt.tag)
    pdefs = build_defs(pt, [p for p, _, _ in pfiles] + ["kernel-shared/volumes.h", "kernel-shared/disk-io.h"])
    for p, f, t in pfiles:
        if t is None:
            if pinned_p:
                raise Fail("missing required btrfs-progs:" + p)
            not_present(out, pt, p, "btrfs-progs:")
            continue
        extract(pt, p, t, f, pdefs, out, "btrfs-progs:", kernel_names)

    bad = t1 = t2 = 0
    for name, path, nd, ne, text, nf in out.checks:
        d2, e2 = second_count(text, nf)
        t1 += nd + ne
        t2 += d2 + e2
        if (nd, ne) != (d2, e2):
            bad += 1
            print("SELFCHECK MISMATCH %s:%s defines %d vs %d enums %d vs %d" % (name, path, nd, d2, ne, e2))
    order = sorted(out.rows.values(), key=lambda r: (r[1], r[4].rsplit(":", 1)[0], int(r[4].rsplit(":", 1)[1]), r[0]))
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with open(a.out, "w", encoding="utf-8", newline="\n") as f:
        f.write("item\tgroup\tvalue\tkey\tref\thow\tnotes\n")
        for r in order:
            f.write("\t".join(x.replace("\t", " ") for x in r) + "\n")
    print("rows=%d files=%d skipped=%d unresolved=%d; selfcheck pass1=%d pass2=%d mismatches=%d" % (
        len(out.rows), len(out.checks), len(out.skipped), len(out.unres), t1, t2, bad))
    if out.unres:
        print("UNRESOLVED:", "; ".join(out.unres[:20]))
    return 1 if bad or (out.unres and pinned and pinned_p) else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Fail as e:
        print("FAIL:", e)
        sys.exit(1)
