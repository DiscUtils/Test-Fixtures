#!/usr/bin/env python3
"""Anchor list on-disk/struct-fields: every field of every on-disk squashfs struct, with byte offset and size.

Sources: linux fs/squashfs/squashfs_fs.h + xz_wrapper.c + lz4_wrapper.c, squashfs-tools squashfs_fs.h and
*_wrapper.h comp-option structs, squashfs-tools-ng include/sqfs/{super,inode,dir,xattr}.h and the option structs
in lib/sqfs/comp/*.c. Also group <source>:encoding (metadata block header, data block size word) from macros.
Columns: item group value key ref how notes. item = <struct>.<field>; group = <source>:<struct>;
value = "offset=O size=S <type>"; key = item|group|value; ref = <source>:path:line symbol.

Run (Git Bash, from anywhere; needs the libclang package):
    ~/.venvs/corpus/Scripts/python -I .claude/skills/corpus-squashfs/scripts/anchors/struct_fields.py \
        --out .corpus-work/squashfs/lists/on-disk/struct-fields.tsv [--at-tag TAG | NAME=TAG,NAME=TAG]
Args: --src-root (default $CORPUS_SRC or ~/.cache/corpus-src), --linux-tag v7.3, --squashfs-tools-tag 4.7.5,
--squashfs-tools-ng-tag v1.3.2, --out (required), --report FILE (self-check text, also on stderr).
--at-tag reruns at another release (bare TAG applies to each source having that tree; NAME is linux,
squashfs-tools or squashfs-tools-ng); refs then carry @TAG. REQUIRED_FROM lists inputs that did not exist in
older releases: before that tag a missing input gives one "not present at <tag>" row, otherwise it exits non-zero.

Method: each input file is parsed alone with libclang (x86_64 Linux, includes stubbed empty, fixed-width type
prelude, function bodies skipped), in a subprocess with a 60 s limit (600 s total). Offsets and sizes come from
clang's record layout of the declarations as written (the squashfs headers are naturally aligned, so this is
the on-disk layout; the self-check proves it by comparing sizes with the known on-disk sizes in all three sources).
Self-check: (1) per struct, the number of ';'-terminated declarations in the body text equals the number of
fields clang reported; (2) sizes equal the known on-disk sizes (same in all sources).
Exit codes: 0 ok, 2 any failure (missing input, diagnostic inside a struct, bit-field, unresolved type, mismatch).
"""
import argparse, json, os, re, subprocess, sys, tempfile, time

FILE_LIMIT, TOTAL_LIMIT = 60, 600

PRELUDE = """\
typedef signed char __s8; typedef unsigned char __u8; typedef short __s16; typedef unsigned short __u16;
typedef int __s32; typedef unsigned int __u32; typedef long long __s64; typedef unsigned long long __u64;
typedef __u16 __le16; typedef __u32 __le32; typedef __u64 __le64;
typedef __u8 u8; typedef __u16 u16; typedef __u32 u32; typedef __u64 u64;
typedef signed char sqfs_s8; typedef short sqfs_s16; typedef int sqfs_s32; typedef long long sqfs_s64;
typedef __u8 sqfs_u8; typedef __u16 sqfs_u16; typedef __u32 sqfs_u32; typedef __u64 sqfs_u64;
typedef __u8 uint8_t; typedef __u16 uint16_t; typedef __u32 uint32_t; typedef __u64 uint64_t;
#define __packed __attribute__((packed))
#define SQFS_API
#define SQFS_INTERNAL
#define SQFS_INLINE
"""

LX = "fs/squashfs/"
TL = "squashfs-tools/"
NG = "include/sqfs/"
LINUX_STRUCTS = ["squashfs_super_block", "squashfs_dir_index", "squashfs_base_inode", "squashfs_ipc_inode",
                 "squashfs_lipc_inode", "squashfs_dev_inode", "squashfs_ldev_inode", "squashfs_symlink_inode",
                 "squashfs_reg_inode", "squashfs_lreg_inode", "squashfs_dir_inode", "squashfs_ldir_inode",
                 "squashfs_dir_entry", "squashfs_dir_header", "squashfs_fragment_entry"]
LINUX_XATTR = ["squashfs_xattr_entry", "squashfs_xattr_val", "squashfs_xattr_id", "squashfs_xattr_id_table"]
TOOLS_STRUCTS = ["squashfs_super_block", "squashfs_dir_index", "squashfs_base_inode_header",
                 "squashfs_ipc_inode_header", "squashfs_lipc_inode_header", "squashfs_dev_inode_header",
                 "squashfs_ldev_inode_header", "squashfs_symlink_inode_header", "squashfs_reg_inode_header",
                 "squashfs_lreg_inode_header", "squashfs_dir_inode_header", "squashfs_ldir_inode_header",
                 "squashfs_dir_entry", "squashfs_dir_header", "squashfs_fragment_entry", "squashfs_xattr_entry",
                 "squashfs_xattr_val", "squashfs_xattr_id", "squashfs_xattr_table"]
# (source, file, [struct names])
PLAN = [
    ("linux", LX + "squashfs_fs.h", LINUX_STRUCTS),
    ("linux", LX + "squashfs_fs.h", LINUX_XATTR),
    ("linux", LX + "xz_wrapper.c", ["disk_comp_opts"]),
    ("linux", LX + "lz4_wrapper.c", ["lz4_comp_opts"]),
    ("squashfs-tools", TL + "squashfs_fs.h", TOOLS_STRUCTS),
    ("squashfs-tools", TL + "gzip_wrapper.h", ["gzip_comp_opts"]),
    ("squashfs-tools", TL + "xz_wrapper.h", ["comp_opts"]),
    ("squashfs-tools", TL + "lzo_wrapper.h", ["lzo_comp_opts"]),
    ("squashfs-tools", TL + "lz4_wrapper.h", ["lz4_comp_opts"]),
    ("squashfs-tools", TL + "zstd_wrapper.h", ["zstd_comp_opts"]),
    ("squashfs-tools-ng", NG + "super.h", ["sqfs_super_t"]),
    ("squashfs-tools-ng", NG + "inode.h", ["sqfs_inode_t", "sqfs_inode_dev_t", "sqfs_inode_dev_ext_t",
        "sqfs_inode_ipc_t", "sqfs_inode_ipc_ext_t", "sqfs_inode_slink_t", "sqfs_inode_slink_ext_t",
        "sqfs_inode_file_t", "sqfs_inode_file_ext_t", "sqfs_inode_dir_t", "sqfs_inode_dir_ext_t"]),
    ("squashfs-tools-ng", NG + "dir.h", ["sqfs_dir_header_t", "sqfs_dir_entry_t", "sqfs_dir_index_t"]),
    ("squashfs-tools-ng", NG + "xattr.h", ["sqfs_xattr_entry_t", "sqfs_xattr_value_t", "sqfs_xattr_id_t",
                                            "sqfs_xattr_id_table_t"]),
    ("squashfs-tools-ng", "lib/sqfs/comp/gzip.c", ["gzip_options_t"]),
    ("squashfs-tools-ng", "lib/sqfs/comp/xz.c", ["xz_options_t"]),
    ("squashfs-tools-ng", "lib/sqfs/comp/lz4.c", ["lz4_options"]),
    ("squashfs-tools-ng", "lib/sqfs/comp/zstd.c", ["zstd_options_t"]),
]
# First release of an input (linux: fs/squashfs added v2.6.29, xattrs v2.6.35, xz v3.1, lz4 v4.11; not checked
# with git here: verify with the v2.6.28/v3.1/v3.16/v5.2 trees before relying on --at-tag).
REQUIRED_FROM = {
    ("linux", LX + "squashfs_fs.h"): "v2.6.29", ("linux", LX + "xz_wrapper.c"): "v3.1",
    ("linux", LX + "lz4_wrapper.c"): "v4.11",
    ("linux", "squashfs_lipc_inode"): "v2.6.35", ("linux", "squashfs_ldev_inode"): "v2.6.35",
    ("linux", "squashfs_xattr_entry"): "v2.6.35", ("linux", "squashfs_xattr_val"): "v2.6.35",
    ("linux", "squashfs_xattr_id"): "v2.6.35", ("linux", "squashfs_xattr_id_table"): "v2.6.35",
    ("linux", "disk_comp_opts"): "v3.1", ("linux", "lz4_comp_opts"): "v4.11",
}
# canonical name -> (linux, tools, ng struct names, known on-disk size in bytes; the flexible tail is excluded)
SIZES = {
    "super_block": ("squashfs_super_block", "squashfs_super_block", "sqfs_super_t", 96),
    "dir_index": ("squashfs_dir_index", "squashfs_dir_index", "sqfs_dir_index_t", 12),
    "base_inode": ("squashfs_base_inode", "squashfs_base_inode_header", "sqfs_inode_t", 16),
    "ipc_inode": ("squashfs_ipc_inode", "squashfs_ipc_inode_header", "sqfs_inode_ipc_t", 20),
    "lipc_inode": ("squashfs_lipc_inode", "squashfs_lipc_inode_header", "sqfs_inode_ipc_ext_t", 24),
    "dev_inode": ("squashfs_dev_inode", "squashfs_dev_inode_header", "sqfs_inode_dev_t", 24),
    "ldev_inode": ("squashfs_ldev_inode", "squashfs_ldev_inode_header", "sqfs_inode_dev_ext_t", 28),
    "symlink_inode": ("squashfs_symlink_inode", "squashfs_symlink_inode_header", "sqfs_inode_slink_t", 24),
    "reg_inode": ("squashfs_reg_inode", "squashfs_reg_inode_header", "sqfs_inode_file_t", 32),
    "lreg_inode": ("squashfs_lreg_inode", "squashfs_lreg_inode_header", "sqfs_inode_file_ext_t", 56),
    "dir_inode": ("squashfs_dir_inode", "squashfs_dir_inode_header", "sqfs_inode_dir_t", 32),
    "ldir_inode": ("squashfs_ldir_inode", "squashfs_ldir_inode_header", "sqfs_inode_dir_ext_t", 40),
    "dir_entry": ("squashfs_dir_entry", "squashfs_dir_entry", "sqfs_dir_entry_t", 8),
    "dir_header": ("squashfs_dir_header", "squashfs_dir_header", "sqfs_dir_header_t", 12),
    "fragment_entry": ("squashfs_fragment_entry", "squashfs_fragment_entry", None, 16),
    "xattr_entry": ("squashfs_xattr_entry", "squashfs_xattr_entry", "sqfs_xattr_entry_t", 4),
    "xattr_val": ("squashfs_xattr_val", "squashfs_xattr_val", "sqfs_xattr_value_t", 4),
    "xattr_id": ("squashfs_xattr_id", "squashfs_xattr_id", "sqfs_xattr_id_t", 16),
    "xattr_id_table": ("squashfs_xattr_id_table", "squashfs_xattr_table", "sqfs_xattr_id_table_t", 16),
    "xz_opts": ("disk_comp_opts", "comp_opts", "xz_options_t", 8),
    "lz4_opts": ("lz4_comp_opts", "lz4_comp_opts", "lz4_options", 8),
    "gzip_opts": (None, "gzip_comp_opts", "gzip_options_t", 8),
    "zstd_opts": (None, "zstd_comp_opts", "zstd_options_t", 4),
}

# squashfs-tools-ng before the include/sqfs/ split (v0.1): one header include/squashfs.h, option structs in lib/comp/*.c.
NG_LEGACY_HDR = "include/squashfs.h"
NG_LEGACY_PLAN = [
    ("squashfs-tools-ng", NG_LEGACY_HDR, ["sqfs_super_t", "sqfs_inode_t", "sqfs_inode_dev_t", "sqfs_inode_dev_ext_t",
        "sqfs_inode_ipc_t", "sqfs_inode_ipc_ext_t", "sqfs_inode_slink_t", "sqfs_inode_slink_ext_t",
        "sqfs_inode_file_t", "sqfs_inode_file_ext_t", "sqfs_inode_dir_t", "sqfs_inode_dir_ext_t",
        "sqfs_dir_header_t", "sqfs_dir_entry_t", "sqfs_dir_index_t", "sqfs_xattr_entry_t", "sqfs_xattr_value_t",
        "sqfs_xattr_id_t", "sqfs_xattr_id_table_t"]),
    ("squashfs-tools-ng", "lib/comp/gzip.c", ["gzip_options_t"]),
    ("squashfs-tools-ng", "lib/comp/xz.c", ["xz_options_t"]),
    ("squashfs-tools-ng", "lib/comp/lz4.c", ["lz4_options"]),
    ("squashfs-tools-ng", "lib/comp/zstd.c", ["zstd_options_t"]),
]

ENCODING = [  # (source, file, macro names)
    ("linux", LX + "squashfs_fs.h", ["SQUASHFS_METADATA_SIZE", "SQUASHFS_COMPRESSED_BIT", "SQUASHFS_COMPRESSED_BIT_BLOCK"]),
    ("squashfs-tools", TL + "squashfs_fs.h", ["SQUASHFS_METADATA_SIZE", "SQUASHFS_COMPRESSED_BIT", "SQUASHFS_COMPRESSED_BIT_BLOCK"]),
    ("squashfs-tools-ng", NG + "block.h", ["SQFS_META_BLOCK_SIZE", "SQFS_IS_BLOCK_COMPRESSED", "SQFS_ON_DISK_BLOCK_SIZE"]),
]


class Fail(Exception):
    pass


def die(msg):
    sys.stderr.write("struct_fields: FAIL: %s\n" % msg)
    sys.exit(2)


def vkey(tag):
    return tuple(int(x) for x in re.findall(r"\d+", tag))


# --- worker --------------------------------------------------------------------------------------
def worker(spec):
    import clang.cindex as ci
    args = ["-x", "c", "-std=gnu11", "-target", "x86_64-pc-linux-gnu", "-D__KERNEL__", "-ferror-limit=0", "-w",
            "-nostdinc", "-include", spec["prelude"], "-I", spec["stub"], "-I", os.path.dirname(spec["path"])]
    tu = ci.Index.create().parse(spec["path"], args=args, options=ci.TranslationUnit.PARSE_SKIP_FUNCTION_BODIES)
    mainp = os.path.normcase(os.path.realpath(spec["path"]))
    diags = [(os.path.normcase(os.path.realpath(d.location.file.name)), d.location.line, d.spelling)
             for d in tu.diagnostics if d.severity >= 3 and d.location.file]
    want = set(spec["names"])
    out = {}

    def flatten(t, base, prefix, acc):
        for f in t.get_fields():
            if f.is_bitfield():
                raise Fail("bit-field %s.%s" % (prefix, f.spelling))
            off = f.get_field_offsetof()
            ft = f.type
            canon = ft.get_canonical()
            if off < 0 or canon.kind == ci.TypeKind.INVALID:
                raise Fail("unresolved %s.%s" % (prefix, f.spelling))
            size = ft.get_size()
            flex = canon.kind == ci.TypeKind.INCOMPLETEARRAY or (
                canon.kind == ci.TypeKind.CONSTANTARRAY and canon.element_count == 0)
            if flex:
                size = 0
            elif size < 0:
                raise Fail("no size for %s.%s" % (prefix, f.spelling))
            decl = canon.get_declaration()
            path = prefix + "." + f.spelling if f.spelling else prefix
            if canon.kind == ci.TypeKind.RECORD and decl.kind in (ci.CursorKind.STRUCT_DECL, ci.CursorKind.UNION_DECL) \
                    and decl.is_definition():
                flatten(canon, base + off, path, acc)
                continue
            acc.append({"path": path, "offset": (base + off) // 8, "size": size, "type": ft.spelling,
                        "flex": flex, "line": f.location.line})

    for ch in tu.cursor.get_children():
        name = sd = None
        if ch.kind == ci.CursorKind.STRUCT_DECL and ch.is_definition() and ch.spelling and "unnamed" not in ch.spelling:
            name, sd = ch.spelling, ch
        elif ch.kind == ci.CursorKind.TYPEDEF_DECL:
            d = ch.underlying_typedef_type.get_canonical().get_declaration()
            if d.kind == ci.CursorKind.STRUCT_DECL and d.is_definition() and ch.spelling in want:
                name, sd = ch.spelling, d
        if name in want and sd is not None and sd.location.file and name not in out and \
                os.path.normcase(os.path.realpath(sd.location.file.name)) == mainp:
            ext = sd.extent
            rec = {"name": name, "line": sd.location.line, "end": ext.end.line, "start": ext.start.line,
                   "size": sd.type.get_size(), "fields": [], "error": "",
                   "diags": [d[2] for d in diags if d[0] == mainp and ext.start.line <= d[1] <= ext.end.line]}
            try:
                flatten(sd.type, 0, name, rec["fields"])
            except Fail as e:
                rec["error"] = str(e)
            out[name] = rec
    json.dump({"structs": list(out.values())}, sys.stdout)


# --- driver --------------------------------------------------------------------------------------
def make_stubs(root, rels, tmp, tagname):
    d = os.path.join(tmp, "stub-" + tagname)
    os.makedirs(d, exist_ok=True)
    pat = re.compile(r'^\s*#\s*include\s*[<"]([^>"]+)[>"]', re.M)
    for rel in rels:
        base = os.path.dirname(rel)
        with open(os.path.join(root, rel), encoding="utf-8", errors="replace") as f:
            text = f.read()
        for inc in pat.findall(text):
            if os.path.exists(os.path.join(root, base, inc)):
                continue
            p = os.path.join(d, inc)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            open(p, "a").close()
    return d


def run_file(path, names, stub, prelude, deadline, rel):
    left = deadline - time.monotonic()
    if left <= 0:
        raise Fail("total time limit exceeded before %s" % rel)
    spec = {"path": path, "names": names, "stub": stub, "prelude": prelude}
    try:
        r = subprocess.run([sys.executable, "-I", os.path.abspath(__file__), "--worker", json.dumps(spec)],
                           capture_output=True, text=True, timeout=min(FILE_LIMIT, left))
    except subprocess.TimeoutExpired:
        raise Fail("parse of %s exceeded the time limit" % rel)
    if r.returncode:
        raise Fail("parse of %s failed: %s" % (rel, (r.stderr or r.stdout).strip()[-500:]))
    return json.loads(r.stdout)


def body_decl_count(text, rec):
    """Second count: ';'-terminated declarations in the struct body text (one member per declaration)."""
    body = "\n".join(text.split("\n")[rec["start"] - 1:rec["end"]])
    body = re.sub(r"/\*.*?\*/", "", body, flags=re.S)
    body = re.sub(r"//[^\n]*", "", body)
    body = re.sub(r"^\s*#[^\n]*\n?", "", body, flags=re.M)
    i, j = body.find("{"), body.rfind("}")
    body = body[i + 1:j]
    if "{" in body:
        raise Fail("nested body in %s: not counted" % rec["name"])
    return sum(1 for s in body.split(";") if s.strip())


def macro_value(text, name):
    m = re.search(r"^[ \t]*#[ \t]*define[ \t]+%s(\([^)]*\))?[ \t]+(.*)$" % re.escape(name), text, re.M)
    if not m:
        raise Fail("macro %s not found" % name)
    line = text[:m.start()].count("\n") + 1
    val = m.group(2).rstrip()
    k = m.end()
    while val.endswith("\\"):
        e = text.find("\n", k + 1)
        e = len(text) if e < 0 else e
        val = val[:-1].rstrip() + " " + text[k + 1:e].strip()
        k = e
    val = re.sub(r"/\*.*?\*/", "", val).strip()
    return m.group(1) or "", val, line


def row(item, group, value, ref, how, notes):
    return [item, group, value, "%s|%s|%s" % (item, group, value), ref, how, notes]


def enc_note(m):
    return {"SQUASHFS_METADATA_SIZE": "uncompressed size of a metadata block",
            "SQUASHFS_COMPRESSED_BIT": "metadata block header (le16): bit 15 set = block stored uncompressed; low 15 bits = on-disk length",
            "SQUASHFS_COMPRESSED_BIT_BLOCK": "data block size word (le32): bit 24 set = block stored uncompressed; low 24 bits = on-disk size, 0 = sparse",
            "SQFS_META_BLOCK_SIZE": "uncompressed size of a metadata block",
            "SQFS_IS_BLOCK_COMPRESSED": "data block size word (le32): bit 24 set = uncompressed",
            "SQFS_ON_DISK_BLOCK_SIZE": "data block size word (le32): low 24 bits = on-disk size"}.get(m, "")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out")
    ap.add_argument("--src-root", default=os.environ.get("CORPUS_SRC") or os.path.expanduser("~/.cache/corpus-src"))
    ap.add_argument("--linux-tag", default="v7.3")
    ap.add_argument("--squashfs-tools-tag", default="4.7.5")
    ap.add_argument("--squashfs-tools-ng-tag", default="v1.3.2")
    ap.add_argument("--at-tag")
    ap.add_argument("--report")
    ap.add_argument("--worker")
    a = ap.parse_args()
    if a.worker:
        worker(json.loads(a.worker))
        return
    if not a.out:
        die("--out is required")
    tags = {"linux": a.linux_tag, "squashfs-tools": a.squashfs_tools_tag, "squashfs-tools-ng": a.squashfs_tools_ng_tag}
    at = {}
    if a.at_tag:
        for part in a.at_tag.split(","):
            if "=" in part:
                k, v = part.split("=", 1)
                if k not in tags:
                    die("unknown source %s in --at-tag" % k)
                at[k] = v
            else:
                for k in tags:
                    if os.path.isdir(os.path.join(a.src_root, k, part)):
                        at[k] = part
    tags.update(at)
    roots = {}
    for k, t in tags.items():
        r = os.path.join(a.src_root, k, t)
        if not os.path.isdir(r):
            die("no tree %s" % r)
        roots[k] = r
    plan = PLAN
    ng_legacy = (os.path.exists(os.path.join(roots["squashfs-tools-ng"], NG_LEGACY_HDR)) and
                 not os.path.isdir(os.path.join(roots["squashfs-tools-ng"], "include/sqfs")))
    if ng_legacy:
        plan = [p for p in PLAN if p[0] != "squashfs-tools-ng"] + NG_LEGACY_PLAN
    suffix = {k: ("@" + t if k in at else "") for k, t in tags.items()}
    tmp = tempfile.mkdtemp(prefix="sqfs-fields-")
    prelude = os.path.join(tmp, "prelude.h")
    with open(prelude, "w") as f:
        f.write(PRELUDE)
    deadline = time.monotonic() + TOTAL_LIMIT
    rows, report, errors = [], [], []
    structs = {}
    stubs = {k: make_stubs(roots[k], [p[1] for p in plan if p[0] == k and os.path.exists(os.path.join(roots[k], p[1]))], tmp, k)
             for k in roots}

    def absent(src, what):
        frm = REQUIRED_FROM.get((src, what))
        return (frm is not None and vkey(tags[src]) < vkey(frm)), frm

    nparsed = 0
    for src, rel, names in plan:
        path = os.path.join(roots[src], rel)
        if not os.path.exists(path):
            ab, frm = absent(src, rel)
            if ab:
                rows.append(row(rel, "%s:file" % src, "not present at %s" % tags[src], "%s:%s%s" % (src, rel, suffix[src]),
                                "absent", "first release of this input: %s" % frm))
            else:
                errors.append("missing input %s:%s" % (src, rel))
            continue
        res = run_file(path, names, stubs[src], prelude, deadline, rel)
        nparsed += 1
        found = {r["name"]: r for r in res["structs"]}
        text = open(path, encoding="utf-8", errors="replace", newline="").read()
        for n in names:
            if n not in found:
                ab, frm = absent(src, n)
                if ab:
                    rows.append(row(n, "%s:%s" % (src, n), "not present at %s" % tags[src], "%s:%s%s" % (src, rel, suffix[src]),
                                    "absent", "first release of this struct: %s" % frm))
                else:
                    errors.append("struct %s not found in %s:%s" % (n, src, rel))
                continue
            rec = found[n]
            if rec["error"] or rec["diags"]:
                errors.append("%s:%s: %s %s" % (src, n, rec["error"], rec["diags"]))
                continue
            try:
                cnt = body_decl_count(text, rec)
                if cnt != len(rec["fields"]):
                    errors.append("%s:%s: text count %d != clang count %d" % (src, n, cnt, len(rec["fields"])))
            except Fail as e:
                errors.append(str(e))
            structs[(src, n)] = rec
            grp = "%s:%s" % (src, n)
            for f in rec["fields"]:
                fld = f["path"].split(".", 1)[1]
                notes = "flexible/zero-length array at the end: variable length, size 0 counted" if f["flex"] else ""
                rows.append(row("%s.%s" % (n, fld), grp, "offset=%d size=%d %s" % (f["offset"], f["size"], f["type"]),
                                "%s:%s:%d %s%s" % (src, rel, f["line"], f["path"], suffix[src]), "libclang layout", notes))
            rows.append(row("%s.sizeof" % n, grp, "size=%d" % rec["size"],
                            "%s:%s:%d struct %s%s" % (src, rel, rec["line"], n, suffix[src]), "libclang layout",
                            "struct size without the flexible tail"))
    for src, rel, macros in ENCODING:
        if ng_legacy and src == "squashfs-tools-ng":
            rel = NG_LEGACY_HDR   # v0.1: the macros that exist are in include/squashfs.h; the others did not exist yet
        path = os.path.join(roots[src], rel)
        if not os.path.exists(path):
            errors.append("missing input %s:%s" % (src, rel))
            continue
        text = open(path, encoding="utf-8", errors="replace", newline="").read()
        for m in macros:
            try:
                par, val, line = macro_value(text, m)
            except Fail as e:
                if ng_legacy and src == "squashfs-tools-ng":
                    rows.append(row(m, "%s:encoding" % src, "not present at %s" % tags[src],
                                    "%s:%s%s" % (src, rel, suffix[src]), "absent", "macro not defined in include/squashfs.h"))
                    continue
                errors.append("%s:%s: %s" % (src, rel, e))
                continue
            rows.append(row(m, "%s:encoding" % src, "%s%s = %s" % (m, par, val),
                            "%s:%s:%d %s%s" % (src, rel, line, m, suffix[src]), "macro text", enc_note(m)))
    p = os.path.join(roots["squashfs-tools-ng"], "lib/sqfs/meta_reader.c")
    if os.path.exists(p):
        for i, l in enumerate(open(p, encoding="utf-8", errors="replace"), 1):
            if "header & 0x8000" in l:
                rows.append(row("meta_header_compressed", "squashfs-tools-ng:encoding", "compressed = (header & 0x8000) == 0",
                                "squashfs-tools-ng:lib/sqfs/meta_reader.c:%d sqfs_meta_reader_read_block%s" % (i, suffix["squashfs-tools-ng"]),
                                "source line", "metadata block header: 2 bytes le16, low 15 bits = on-disk length, bit 15 set = stored uncompressed"))
                break
        else:
            errors.append("squashfs-tools-ng meta_reader.c: 0x8000 test not found")
    else:
        errors.append("missing input squashfs-tools-ng:lib/sqfs/meta_reader.c")

    ncmp = 0
    for canon, (lx, tl, ng, size) in SIZES.items():
        for src, n in (("linux", lx), ("squashfs-tools", tl), ("squashfs-tools-ng", ng)):
            if n and (src, n) in structs:
                ncmp += 1
                want = size - 16 if (src == "squashfs-tools-ng" and canon.endswith("_inode") and canon != "base_inode") else size
                if structs[(src, n)]["size"] != want:
                    errors.append("size of %s:%s is %d, expected %d" % (src, n, structs[(src, n)]["size"], want))
    seen = set()
    for r in rows:
        if r[3] in seen:
            errors.append("duplicate key " + r[3])
        seen.add(r[3])
    report.append("self-check: %d files parsed, %d structs, %d rows; text-vs-clang field counts checked for every struct; "
                  "%d sizes compared with the known on-disk sizes; %d errors" % (nparsed, len(structs), len(rows), ncmp, len(errors)))
    report += ["ERROR " + e for e in errors]
    txt = "\n".join(report)
    sys.stderr.write(txt + "\n")
    if a.report:
        with open(a.report, "w") as f:
            f.write(txt + "\n")
    if errors:
        die("%d errors" % len(errors))
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with open(a.out, "w", encoding="utf-8", newline="\n") as f:
        f.write("item\tgroup\tvalue\tkey\tref\thow\tnotes\n")
        for r in rows:
            f.write("\t".join(r) + "\n")


if __name__ == "__main__":
    try:
        main()
    except Fail as e:
        die(str(e))
