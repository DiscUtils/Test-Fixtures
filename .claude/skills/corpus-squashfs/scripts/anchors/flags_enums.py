#!/usr/bin/env python3
"""flags_enums.py - list every SquashFS on-disk flag bit and enumerated value (anchor list on-disk/flags-enums) as a TSV.

Run:    python -I flags_enums.py --out OUT.tsv [--src-root DIR] [--linux-tag v7.3] [--squashfs-tools-tag 4.7.5]
                                 [--squashfs-tools-ng-tag v1.3.2] [--at-tag TAG | NAME=TAG,NAME=TAG]
        --src-root defaults to $CORPUS_SRC or ~/.cache/corpus-src; trees are <src-root>/<name>/<tag>.
        --at-tag reruns at another release (bare TAG applies to every source; NAME is linux, squashfs-tools or
        squashfs-tools-ng); refs then carry @TAG. With --at-tag a missing input (or a group with no match) gives one
        "not present at <tag>" row (REQUIRED_FROM below is empty: all inputs exist from the first release with 4.0 format);
        without --at-tag a missing input exits non-zero.
Needs:  Python 3.8+, standard library only.
Output: TSV  item<TAB>group<TAB>value<TAB>key<TAB>ref<TAB>how<TAB>notes ; key = item|group|value (unique); group =
        <source>:<set>; value = the number (decimal; hex/bit position in how/notes). Sorted by group, then value.
Method: Pass 1 strips comments, joins continued lines, reads object-like `#define NAME value` and `enum {A = v, B}`
        members matching a per-group name pattern; values are evaluated by a restricted evaluator (ints, shifts, casts,
        octal, names defined in the same file). Static tables `{ "name", ID, 0 }` (xz bcj filters, gzip strategies) give
        index = bit number. Compressor option structs are read from the struct body (types int=4, short=2, u32=4, ...)
        so offset and size are exact (squashfs-tools structs are packed by the wrapper's own layout: no padding occurs).
        Flag-bit groups carry the mask 1<<bit in `how`. Pass 2 (self-check) recounts per (file, group) with a different
        scan (whole-text regex) and must equal pass 1.
Exit:   0 ok; 1 on any missing file, empty required group, unparsable value, self-check mismatch, timeout.
"""
import argparse, ast, os, re, sys, time

T0 = time.time()
TOTAL_S = 300
REQUIRED_FROM = {}


class Fail(Exception):
    pass


LX = "linux"; ST = "squashfs-tools"; NG = "squashfs-tools-ng"
STD = "squashfs-tools/"          # subdir of the squashfs-tools tree
NGI = "include/sqfs/"
NG_LEGACY_HDR = "include/squashfs.h"   # ng v0.1: one header instead of include/sqfs/*.h

# (source, file, group, name regex, kind, note)   kind: flagbit | value | mask
DEFS = [
    (LX, "fs/squashfs/squashfs_fs.h", "linux:superblock-flag-bits", r"SQUASHFS_(NOI|NOD|NOF|NO_FRAG|ALWAYS_FRAG|DUPLICATE|EXPORT|COMP_OPT)", "flagbit", "bit number in superblock.flags (le16)"),
    (LX, "fs/squashfs/squashfs_fs.h", "linux:inode-type", r"SQUASHFS_\w+_TYPE", "value", "inode_type le16 in inode header"),
    (LX, "fs/squashfs/squashfs_fs.h", "linux:compression-id", r"(ZLIB|LZMA|LZO|XZ|LZ4|ZSTD)_COMPRESSION", "value", "superblock.compression_id le16"),
    (LX, "fs/squashfs/squashfs_fs.h", "linux:xattr-type", r"SQUASHFS_XATTR_(USER|TRUSTED|SECURITY|VALUE_OOL|PREFIX_MASK)", "value", "xattr entry type le16"),
    (LX, "fs/squashfs/squashfs_fs.h", "linux:size-bits", r"SQUASHFS_COMPRESSED_BIT(_BLOCK)?", "value", "bit set = UNCOMPRESSED; plain: le16 metadata header; _BLOCK: le32 data block / fragment size"),
    (LX, "fs/squashfs/squashfs_fs.h", "linux:sentinel", r"SQUASHFS_INVALID_\w+", "value", "none-sentinel (-1LL is 0xffffffffffffffff as u64)"),
    (LX, "fs/squashfs/squashfs_fs.h", "linux:version-limits", r"SQUASHFS_(MAJOR|MINOR|METADATA_SIZE|FILE_MAX_SIZE|FILE_MAX_LOG|NAME_LEN|DIR_COUNT|BLOCK_OFFSET)", "value", "format constants"),
    (LX, "include/uapi/linux/magic.h", "linux:magic", r"SQUASHFS_MAGIC", "value", "superblock.s_magic le32 (bytes 'hsqs')"),
    (ST, STD + "squashfs_fs.h", "squashfs-tools:superblock-flag-bits", r"SQUASHFS_(NOI|NOD|CHECK|NOF|NO_FRAG|ALWAYS_FRAG|DUPLICATE|EXPORT|NOX|NO_XATTR|COMP_OPT|NOID)", "flagbit", "bit number in superblock.flags (le16)"),
    (ST, STD + "squashfs_fs.h", "squashfs-tools:inode-type", r"SQUASHFS_\w+_TYPE", "value", "inode_type le16"),
    (ST, STD + "squashfs_fs.h", "squashfs-tools:compression-id", r"(ZLIB|LZMA|LZO|XZ|LZ4|ZSTD)_COMPRESSION", "value", "superblock.compression_id le16"),
    (ST, STD + "squashfs_fs.h", "squashfs-tools:xattr-type", r"SQUASHFS_XATTR_(USER|TRUSTED|SECURITY|VALUE_OOL|PREFIX_MASK)", "value", "xattr entry type"),
    (ST, STD + "squashfs_fs.h", "squashfs-tools:size-bits", r"SQUASHFS_COMPRESSED_BIT(_BLOCK)?", "value", "bit set = UNCOMPRESSED"),
    (ST, STD + "squashfs_fs.h", "squashfs-tools:sentinel", r"SQUASHFS_(INVALID(_\w+)?|USED_BLK|MARKER_BYTE)", "value", "none/marker sentinels (writer internal for USED_BLK, MARKER_BYTE)"),
    (ST, STD + "squashfs_fs.h", "squashfs-tools:magic-version", r"SQUASHFS_(MAGIC\w*|MAJOR|MINOR)", "value", "magic / version; MAGIC_SWAP is the byte-swapped magic, STREAMED is the pseudo-superblock for streamed output"),
    (ST, STD + "squashfs_fs.h", "squashfs-tools:format-limits", r"SQUASHFS_(METADATA_SIZE|METADATA_LOG|FILE_SIZE|FILE_MAX_SIZE|FILE_MAX_LOG|IDS|NAME_LEN|DIR_COUNT|SYMLINK_MAX)", "value", "format constants"),
    (ST, STD + "gzip_wrapper.h", "squashfs-tools:gzip-defaults", r"GZIP_DEFAULT_\w+", "value", "gzip compressor defaults"),
    (ST, STD + "lz4_wrapper.h", "squashfs-tools:lz4-options", r"LZ4_(LEGACY|FLAGS_MASK|HC)", "value", "lz4 comp_opts: version (LEGACY=1), flags (HC bit0)"),
    (ST, STD + "lzo_wrapper.h", "squashfs-tools:lzo-algorithm", r"SQUASHFS_LZO1X_(1|1_11|1_12|1_15|999)", "value", "lzo comp_opts.algorithm"),
    (ST, STD + "lzo_wrapper.h", "squashfs-tools:lzo-level", r"SQUASHFS_LZO1X_999_COMP_DEFAULT", "value", "lzo level default (valid 1..9 for LZO1X_999)"),
    (ST, STD + "zstd_wrapper.h", "squashfs-tools:zstd-defaults", r"ZSTD_DEFAULT_COMPRESSION_LEVEL", "value", "zstd level default"),
    (ST, STD + "xz_wrapper.h", "squashfs-tools:xz-defaults", r"MEMLIMIT", "value", "writer memory limit (not on disk)"),
    (NG, NGI + "super.h", "squashfs-tools-ng:superblock-flag-masks", r"SQFS_FLAG_\w+", "mask", "mask in superblock.flags (le16)"),
    (NG, NGI + "super.h", "squashfs-tools-ng:compression-id", r"SQFS_COMP_(GZIP|LZMA|LZO|XZ|LZ4|ZSTD|MIN|MAX)", "value", "superblock.compression_id"),
    (NG, NGI + "super.h", "squashfs-tools-ng:magic-version", r"SQFS_(MAGIC|VERSION_MAJOR|VERSION_MINOR|MIN_BLOCK_SIZE|MAX_BLOCK_SIZE|DEFAULT_BLOCK_SIZE|DEVBLK_SIZE)", "value", "magic / version / block size limits"),
    (NG, NGI + "inode.h", "squashfs-tools-ng:inode-type", r"SQFS_INODE_(DIR|FILE|SLINK|BDEV|CDEV|FIFO|SOCKET|EXT_\w+)", "value", "inode_type le16 (EXT_ = extended)"),
    (NG, NGI + "inode.h", "squashfs-tools-ng:inode-mode-bits", r"SQFS_INODE_(OTHERS|GROUP|OWNER)_\w+|SQFS_INODE_(STICKY|SET_GID|SET_UID)|SQFS_INODE_MODE_\w+", "value", "permission/mode bits in inode.mode (octal in source)"),
    (NG, NGI + "xattr.h", "squashfs-tools-ng:xattr-type", r"SQFS_XATTR_(USER|TRUSTED|SECURITY|FLAG_OOL|PREFIX_MASK)", "value", "xattr entry type; FLAG_OOL = out-of-line value"),
    (NG, NGI + "block.h", "squashfs-tools-ng:block-size", r"SQFS_META_BLOCK_SIZE", "value", "metadata block size"),
    (NG, NGI + "block.h", "squashfs-tools-ng:block-flags", r"SQFS_BLK_\w+", "mask", "library-internal block flags (not on disk)"),
    (NG, NGI + "compressor.h", "squashfs-tools-ng:compressor-flags", r"SQFS_COMP_FLAG_\w+", "mask", "bits of the compressor option flags field (xz le32 flags: filters at bits 0..5, EXTREME 0x100; lz4 HC bit0; gzip strategy bits; UNCOMPRESS 0x8000 generic)"),
    (NG, NGI + "compressor.h", "squashfs-tools-ng:lzo-algorithm", r"SQFS_LZO1X_\w+", "value", "lzo algorithm ids"),
    (NG, NGI + "compressor.h", "squashfs-tools-ng:compressor-defaults-limits", r"SQFS_(GZIP|LZO|ZSTD|XZ|LZMA)_(MIN|MAX|DEFAULT)_\w+|SQFS_LZO_DEFAULT_ALG", "value", "levels, window sizes, dictionary size limits (XZ dictionary: MIN=META_BLOCK_SIZE 8192, MAX=MAX_BLOCK_SIZE)"),
]

# kernel decompressor wrappers: optional (may hold no matching constant)
KERNEL_OPT = [("fs/squashfs/lz4_wrapper.c", "LZ4_LEGACY"), ("fs/squashfs/lzo_wrapper.c", "LZO_\\w+"),
              ("fs/squashfs/zstd_wrapper.c", "ZSTD_\\w+")]

# static tables: (source, file, group, table-start regex, entry regex, note)
TABLES = [
    (ST, STD + "xz_wrapper.c", "squashfs-tools:xz-bcj-filter-bit", r"static struct bcj bcj\[\]", r'\{\s*"(\w+)"\s*,\s*(\w+)\s*,\s*\d+\s*\}',
     "xz comp_opts.flags bit = table index (flags le32 @4); mask=1<<index; filter id from liblzma"),
    (ST, STD + "gzip_wrapper.c", "squashfs-tools:gzip-strategy-bit", r"static struct strategy strategy\[\]", r'\{\s*"(\w+)"\s*,\s*(\w+)\s*,\s*\d+\s*\}',
     "gzip comp_opts.strategy bit = table index (strategy le16 @6); mask=1<<index; zlib strategy constant"),
]

# compressor option structs: (source, file, struct name, group, note)
STRUCTS = [
    (ST, STD + "xz_wrapper.h", "comp_opts", "squashfs-tools:xz-opts-layout", "xz: dictionary size must be 2^n or 2^n+2^(n+1), >= 8192 (xz_wrapper.c:207-219); flags = bcj filter bits"),
    (ST, STD + "gzip_wrapper.h", "gzip_comp_opts", "squashfs-tools:gzip-opts-layout", "gzip: level 1..9, window 8..15, strategy bitmask"),
    (ST, STD + "lz4_wrapper.h", "lz4_comp_opts", "squashfs-tools:lz4-opts-layout", "lz4: version=1 (legacy), flags bit0 = HC"),
    (ST, STD + "lzo_wrapper.h", "lzo_comp_opts", "squashfs-tools:lzo-opts-layout", "lzo: algorithm 0..4, level (1..9 for 1x_999)"),
    (ST, STD + "zstd_wrapper.h", "zstd_comp_opts", "squashfs-tools:zstd-opts-layout", "zstd: level 1..22"),
]
TYPE_SIZE = {"int": 4, "unsigned int": 4, "short": 2, "unsigned short": 2, "char": 1, "long long": 8}


def check_time():
    if time.time() - T0 > TOTAL_S:
        raise Fail("timeout")


def strip_comments(t):
    t = re.sub(r"/\*.*?\*/", lambda m: "\n" * m.group(0).count("\n"), t, flags=re.S)
    return re.sub(r"//[^\n]*", "", t)


def numval(expr, syms):
    e = expr.strip()
    e = re.sub(r"\(\s*(unsigned\s+int|unsigned|long\s+long|int|u32|u64|uint32_t|uint64_t)\s*\)", "", e)
    e = re.sub(r"\b(0[xX][0-9a-fA-F]+|\d+)[uUlL]+\b", r"\1", e)
    e = re.sub(r"\bLZMA_VLI_C\(\s*(\w+)\s*\)", r"\1", e)
    e = re.sub(r"\b0([0-7]+)\b", lambda m: "0o" + m.group(1), e)
    e = re.sub(r"\b[A-Za-z_]\w*\b", lambda m: str(syms[m.group(0)]) if m.group(0) in syms and syms[m.group(0)] is not None else m.group(0), e)
    try:
        tree = ast.parse(e, mode="eval")
    except SyntaxError:
        return None
    for n in ast.walk(tree):
        if not isinstance(n, (ast.Expression, ast.BinOp, ast.UnaryOp, ast.Constant, ast.LShift, ast.RShift, ast.Add, ast.Sub,
                              ast.Mult, ast.BitOr, ast.BitAnd, ast.USub, ast.Invert, ast.UAdd, ast.FloorDiv)):
            return None
    try:
        return eval(compile(tree, "<e>", "eval"), {"__builtins__": {}})
    except Exception:
        return None


def parse_items(text):
    """pass 1: ordered [(name, expr, line)] from #define and enum members; line numbers from the original text."""
    raw = text.split("\n")
    clean = strip_comments(text).split("\n")
    items = []
    i = 0
    while i < len(clean):
        ln = clean[i]
        start = i
        while ln.rstrip().endswith("\\") and i + 1 < len(clean):
            i += 1
            ln = ln.rstrip()[:-1] + " " + clean[i]
        m = re.match(r"\s*#\s*define\s+([A-Za-z_]\w*)(?!\()\s+(.+?)\s*$", ln)
        if m:
            items.append((m.group(1), m.group(2), start + 1))
        i += 1
    # enums
    body = strip_comments(text)
    for em in re.finditer(r"\benum\b[^{;]*\{(.*?)\}", body, flags=re.S):
        base = body[:em.start(1)].count("\n") + 1
        prev = None
        for k, part in enumerate(em.group(1).split("\n")):
            for mem in re.finditer(r"(?:^|,)\s*([A-Za-z_]\w*)\s*(?:=\s*([^,]+?))?\s*(?=,|$)", part.strip()):
                nm, ex = mem.group(1), mem.group(2)
                if ex is None:
                    ex = "(%s) + 1" % prev if prev is not None else "0"
                items.append((nm, ex, base + k))
                prev = nm
    return items, raw


def read(root, name, tag, rel, at):
    p = os.path.join(root, name, tag, rel)
    if not os.path.isfile(p):
        return None
    with open(p, encoding="utf-8", errors="replace") as f:
        return f.read()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--src-root", default=os.environ.get("CORPUS_SRC") or os.path.expanduser("~/.cache/corpus-src"))
    ap.add_argument("--linux-tag", default="v7.3")
    ap.add_argument("--squashfs-tools-tag", default="4.7.5")
    ap.add_argument("--squashfs-tools-ng-tag", default="v1.3.2")
    ap.add_argument("--at-tag", default=None)
    a = ap.parse_args()
    tags = {LX: a.linux_tag, ST: a.squashfs_tools_tag, NG: a.squashfs_tools_ng_tag}
    at = bool(a.at_tag)
    if a.at_tag:
        if "=" in a.at_tag:
            for kv in a.at_tag.split(","):
                k, v = kv.split("=", 1)
                if k not in tags:
                    raise Fail("unknown source " + k)
                tags[k] = v
        else:
            for k in tags:
                if os.path.isdir(os.path.join(a.src_root, k, a.at_tag)):
                    tags[k] = a.at_tag
    suffix = lambda s: ("@" + tags[s]) if at else ""
    rows = {}
    counts1, counts2 = {}, {}

    def add(item, group, value, ref, how, notes):
        key = "%s|%s|%s" % (item, group, value)
        if key in rows:
            raise Fail("duplicate key " + key)
        rows[key] = [item, group, str(value), key, ref, how, notes]

    def absent(src, group, rel, what="file"):
        if not at:
            raise Fail("missing %s %s/%s at %s" % (what, src, rel, tags[src]))
        add("(none)", group, "n/a", "%s:%s%s" % (src, rel, suffix(src)), "absent", "not present at " + tags[src])

    cache = {}
    # squashfs-tools-ng before the include/sqfs/ split (v0.1): all its headers are one include/squashfs.h
    ng_legacy = (os.path.isfile(os.path.join(a.src_root, NG, tags[NG], NG_LEGACY_HDR)) and
                 not os.path.isdir(os.path.join(a.src_root, NG, tags[NG], "include/sqfs")))
    for (src, rel, group, pat, kind, note) in DEFS:
        check_time()
        if ng_legacy and src == NG and rel.startswith(NGI):
            rel = NG_LEGACY_HDR
        key = (src, rel)
        if key not in cache:
            t = read(a.src_root, src, tags[src], rel, at)
            if t is None:
                cache[key] = None
            else:
                items, raw = parse_items(t)
                syms = {}
                for nm, ex, ln in items:
                    syms[nm] = numval(ex, syms)
                cache[key] = (t, items, raw, syms)
        c = cache[key]
        if c is None:
            absent(src, group, rel)
            continue
        t, items, raw, syms = c
        rx = re.compile(pat)
        n = 0
        for nm, ex, ln in items:
            if not rx.fullmatch(nm):
                continue
            v = syms[nm]
            if v is None:
                v2 = numval(ex, syms)
                if v2 is None:
                    # symbolic alias of an unresolved name: keep expression text
                    add(nm, group, ex, "%s:%s:%d %s%s" % (src, rel, ln, nm, suffix(src)), "expr", note + "; value not a plain number")
                    n += 1
                    continue
                v = v2
            if kind == "flagbit":
                how, val = "text-only bit=%d mask=0x%04x" % (v, 1 << v), v
            elif kind == "mask":
                how, val = "text-only mask=0x%x" % v, v
            else:
                how, val = "text-only hex=%s" % (hex(v) if v >= 0 else hex(v & 0xFFFFFFFFFFFFFFFF)), v
            if v < 0:
                val = "%d" % v
            add(nm, group, val, "%s:%s:%d %s%s" % (src, rel, ln, nm, suffix(src)), how, note)
            n += 1
        counts1[(src, rel, group)] = n
        # pass 2: whole-text regex recount (defines + enum members)
        body = strip_comments(t)
        names = set(re.findall(r"^[ \t]*#[ \t]*define[ \t]+([A-Za-z_]\w*)(?=[ \t]+\S)", body, flags=re.M))
        for em in re.finditer(r"\benum\b[^{;]*\{(.*?)\}", body, flags=re.S):
            names |= set(re.findall(r"(?:^|[,{\n])\s*([A-Za-z_]\w*)\s*(?:=|,|$)", em.group(1)))
        counts2[(src, rel, group)] = len([x for x in names if rx.fullmatch(x)])
        if n == 0:
            if not at:
                raise Fail("empty group %s in %s" % (group, rel))
            add("(none)", group, "n/a", "%s:%s%s" % (src, rel, suffix(src)), "absent", "not present at " + tags[src])

    # kernel decompressor wrappers (optional)
    for rel, pat in KERNEL_OPT:
        t = read(a.src_root, LX, tags[LX], rel, at)
        if t is None:
            print("optional-absent: linux:%s (file missing)" % rel)
            continue
        items, raw = parse_items(t)
        rx = re.compile(pat)
        hit = [x for x in items if rx.fullmatch(x[0])]
        if not hit:
            print("optional-absent: linux:%s has no constant matching %s" % (rel, pat))
        for nm, ex, ln in hit:
            v = numval(ex, {})
            if v is not None:
                add(nm, "linux:decompressor-constants", v, "%s:%s:%d %s%s" % (LX, rel, ln, nm, suffix(LX)), "text-only", "kernel wrapper constant")

    # tables
    for (src, rel, group, start, ent, note) in TABLES:
        t = read(a.src_root, src, tags[src], rel, at)
        if t is None:
            absent(src, group, rel)
            continue
        body = strip_comments(t)
        m = re.search(start + r"\s*=\s*\{(.*?)\n\};", body, flags=re.S)
        if not m:
            if at:
                absent(src, group, rel, "table"); continue
            raise Fail("table not found %s in %s" % (start, rel))
        base = body[:m.start(1)].count("\n") + 1
        es = []
        for k, line in enumerate(m.group(1).split("\n")):
            for e in re.finditer(ent, line):
                es.append((e.group(1), e.group(2), base + k))
        cnt2 = len(re.findall(r'^\s*\{\s*"', m.group(1), flags=re.M))
        if len(es) != cnt2 or not es:
            raise Fail("table self-check mismatch in %s: %d vs %d" % (rel, len(es), cnt2))
        for idx, (nm, ident, ln) in enumerate(es):
            add(nm, group, idx, "%s:%s:%d %s%s" % (src, rel, ln, nm, suffix(src)), "text-only bit=%d mask=0x%x id=%s" % (idx, 1 << idx, ident), note)

    # structs
    for (src, rel, sname, group, note) in STRUCTS:
        t = read(a.src_root, src, tags[src], rel, at)
        if t is None:
            absent(src, group, rel)
            continue
        body = strip_comments(t)
        m = re.search(r"struct\s+%s\s*\{(.*?)\};" % re.escape(sname), body, flags=re.S)
        if not m:
            if at:
                absent(src, group, rel, "struct"); continue
            raise Fail("struct %s not found in %s" % (sname, rel))
        base = body[:m.start(1)].count("\n") + 1
        off = 0
        for k, line in enumerate(m.group(1).split("\n")):
            fm = re.match(r"\s*([A-Za-z_ ]+?)\s+(\w+)\s*;", line)
            if not fm:
                continue
            ty, nm = fm.group(1).strip(), fm.group(2)
            if ty not in TYPE_SIZE:
                raise Fail("unknown type %s in %s" % (ty, rel))
            sz = TYPE_SIZE[ty]
            if off % sz:
                raise Fail("misaligned field %s" % nm)
            add(nm, group, "offset=%d size=%d" % (off, sz), "%s:%s:%d %s.%s%s" % (src, rel, base + k, sname, nm, suffix(src)),
                "offset=%d size=%d le%d" % (off, sz, sz * 8), note)
            off += sz
        add("(total)", group, "size=%d" % off, "%s:%s:%d struct %s%s" % (src, rel, base - 1, sname, suffix(src)), "size=%d" % off, note)

    # self-check
    bad = [(k, counts1[k], counts2[k]) for k in counts1 if counts1[k] != counts2[k]]
    if bad:
        for b in bad:
            print("SELF-CHECK MISMATCH", b, file=sys.stderr)
        raise Fail("self-check mismatch in %d groups" % len(bad))
    if not rows:
        raise Fail("no rows")

    def sk(r):
        try:
            return (r[1], 0, int(r[2].split()[0].split("=")[-1]), r[0])
        except ValueError:
            return (r[1], 1, 0, r[0])
    out = sorted(rows.values(), key=sk)
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with open(a.out, "w", encoding="utf-8", newline="\n") as f:
        f.write("item\tgroup\tvalue\tkey\tref\thow\tnotes\n")
        for r in out:
            f.write("\t".join(x.replace("\t", " ") for x in r) + "\n")
    groups = {}
    for r in out:
        groups[r[1]] = groups.get(r[1], 0) + 1
    print("ok: %d rows, %d groups; self-check passed (%d group/file counts)" % (len(out), len(groups), len(counts1)))
    for g in sorted(groups):
        print("  %s %d" % (g, groups[g]))


if __name__ == "__main__":
    try:
        main()
    except Fail as e:
        print("flags_enums.py: FAIL: %s" % e, file=sys.stderr)
        sys.exit(1)
