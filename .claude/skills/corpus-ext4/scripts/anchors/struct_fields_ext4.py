#!/usr/bin/env python3
"""Anchor list: fields of the on-disk structs of the ext4 driver and of e2fsprogs.

Writes struct-fields-ext4.tsv (one row per leaf field, union member paths included; value is
OFFSET:SIZE in bytes, SIZE 0 for a flexible array member) and checks it against the field tables of
Documentation/filesystems/ext4/*.rst. Columns: item group value key ref how notes (key = item|group|value,
unique). Groups of e2fsprogs rows start with "e2fsprogs:". A field whose presence depends on the inode
size (offset >= 128 of the large inode) or whose length is variable says so in notes.

Run (Git Bash, from anywhere):
    ~/.venvs/corpus/Scripts/python -I .claude/skills/corpus-ext4/scripts/anchors/struct_fields_ext4.py \
        --out struct-fields-ext4.tsv [--at-tag TAG | NAME=TAG,NAME=TAG]
--at-tag reruns at another release (a bare TAG applies to each source that has it; NAME is linux or
e2fsprogs); refs then carry @TAG. An input declared in REQUIRED_FROM and missing before its tag gives one
"not present at <tag>" row; from its tag on, or when not declared, a missing input exits non-zero.

Needs: Python 3 with the `libclang` package (pip install libclang); git on PATH only when a tag is
read with `git show` (the tree at <src-root>/<name>/<tag> is used when it exists).

Arguments:
    --src-root       default $CORPUS_SRC or ~/.cache/corpus-src
    --linux-tag      default v7.3
    --e2fsprogs-tag  default v1.47.4
    --out            TSV to write (required)
    --log-extra      optional file that receives the self-check report (also printed on stderr)

Method: every fs/ext4 file that mentions __le16/32/64 is narrowed to by text, then parsed on its
own with libclang (x86_64 Linux target, every #include replaced by an empty stub, a small prelude
that defines the fixed-width types), each parse in a subprocess with a 60 s limit, 600 s in total.
Function bodies are skipped. Offsets and sizes come from clang's record layout. A struct with a
diagnostic inside its definition, a field of unresolved type, a bit-field or a missing expected
file/struct exits non-zero. Exit codes: 0 ok, 2 any failure.
"""
import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import time

FILE_LIMIT = 60
TOTAL_LIMIT = 600

# --- what must be found --------------------------------------------------------------------------
LINUX_REQUIRED = {
    "fs/ext4/ext4.h": ["ext4_super_block", "ext4_group_desc", "ext4_inode", "ext4_dir_entry",
                       "ext4_dir_entry_2", "ext4_dir_entry_tail", "ext4_dir_entry_hash",
                       "ext4_orphan_block_tail", "mmp_struct"],
    "fs/ext4/ext4_extents.h": ["ext4_extent", "ext4_extent_idx", "ext4_extent_header",
                               "ext4_extent_tail"],
    "fs/ext4/xattr.h": ["ext4_xattr_header", "ext4_xattr_entry", "ext4_xattr_ibody_header"],
    "fs/ext4/namei.c": ["fake_dirent", "dx_root_info", "dx_root", "dx_entry", "dx_countlimit",
                        "dx_node", "dx_tail"],
    "fs/ext4/fast_commit.h": ["ext4_fc_tl", "ext4_fc_head", "ext4_fc_add_range",
                              "ext4_fc_del_range", "ext4_fc_dentry_info", "ext4_fc_inode",
                              "ext4_fc_tail"],
    "fs/ext4/acl.h": ["ext4_acl_entry", "ext4_acl_entry_short", "ext4_acl_header"],
}
# Inputs that did not exist yet at the oldest supported release (linux v2.6.28, e2fsprogs v1.41.0), with the release
# from which each exists (checked with git against the tags of both repositories). Before it a missing late file,
# a late struct that is not in its file, or the documentation tables give one "not present at <tag>" row; from it on
# they fail like every other missing file or struct.
DOC_MIN_COMPARED = 150
REQUIRED_FROM = {
    ("linux", "fs/ext4/fast_commit.h"): "v5.10",
    ("linux", "ext4_dir_entry_hash"): "v5.13", ("linux", "ext4_orphan_block_tail"): "v5.15",
    ("linux", "mmp_struct"): "v3.0", ("linux", "ext4_extent_tail"): "v3.5",
    ("linux", "ext4_dir_entry_tail"): "v3.5", ("linux", "dx_tail"): "v3.5",
    ("e2fsprogs", "mmp_struct"): "v1.40",
    ("linux", "Documentation/filesystems/ext4"): "v4.20",
}
LINUX_LATE_FILES = {k[1] for k in REQUIRED_FROM if k[0] == "linux" and "/" in k[1] and not k[1].startswith("Doc")}
LINUX_LATE_STRUCTS = {k[1] for k in REQUIRED_FROM if k[0] == "linux" and "/" not in k[1]}
E2FS_LATE_STRUCTS = {k[1] for k in REQUIRED_FROM if k[0] == "e2fsprogs"}
ABSENT = []     # "not present at <tag>" rows collected while reading
E2FS_FILES = ["lib/ext2fs/ext2_fs.h", "lib/ext2fs/ext3_extents.h"]
# structs of those headers that are not on-disk layouts (reason kept for the log)
E2FS_EXCLUDE = {
    "ext3_ext_path": "in-memory path with pointers",
    "ext2_new_group_input": "ioctl argument",
    "ext4_new_group_input": "ioctl argument",
    "ext4_encryption_policy": "ioctl argument",
    "ext4_encryption_key": "ioctl argument",
}
# expected sizes (bytes): linux BUILD_BUG_ON(sizeof(struct ext4_inode) & 3) in fs/ext4/inode.c,
# super.rst / group_descr.rst / mmp.rst sizes, e2fsprogs EXT2_GOOD_OLD_INODE_SIZE 128
LINUX_SIZES = {"ext4_super_block": 1024, "ext4_group_desc": 64, "ext4_inode": 160,
               "mmp_struct": 1024, "ext4_extent": 12, "ext4_extent_idx": 12,
               "ext4_extent_header": 12, "ext4_xattr_header": 32, "ext4_xattr_entry": 16,
               "ext4_dir_entry_tail": 12}
E2FS_SIZES = {"ext2_super_block": 1024, "ext4_group_desc": 64, "ext2_inode": 128,
              "ext3_extent": 12, "ext3_extent_idx": 12, "ext3_extent_header": 12,
              "mmp_struct": 1024}

# documented offsets that disagree with the struct and are explained by a documentation error:
# (struct, field) -> citation of both sides, filled in only after the mismatch was read.
DOC_EXPLAINED = {
    ("ext4_super_block", "s_reserved"):
        "documentation error: Documentation/filesystems/ext4/super.rst:494 lists s_reserved[94] at 0x284 "
        "and has no row for s_def_resuid_hi / s_def_resgid_hi; fs/ext4/ext4.h:1496-1498 declares "
        "s_def_resuid_hi at 644, s_def_resgid_hi at 646 and s_reserved[93] at 648; s_checksum is at 1020 "
        "in both (super.rst:497 0x3FC, fs/ext4/ext4.h:1499)",
    ("dx_root", "entries"):
        "documentation error: Documentation/filesystems/ext4/directory.rst:324 lists entries[0] at 0x28 "
        "after rows for limit (0x20), count (0x22) and block (0x24); fs/ext4/namei.c:262 declares "
        "entries[] at offset 32, where dx_countlimit (fs/ext4/namei.c:229) overlays the hash of "
        "entries[0] (fs/ext4/namei.c:235) and block is entries[0].block at 36",
    ("dx_node", "entries"):
        "documentation error: Documentation/filesystems/ext4/directory.rst:396 lists entries[0] at 0x12 "
        "after limit (0x8), count (0xA) and block (0xE); fs/ext4/namei.c:268 declares entries[] at "
        "offset 8 with dx_countlimit (fs/ext4/namei.c:229) overlaying entries[0].hash, so block is at "
        "12 (0xC)",
}

# Documentation errors that exist only in older releases, matched by (struct, field, documented offset) so that they
# explain only that exact disagreement. Read at linux v5.2 and v5.15.
DOC_EXPLAINED_AT = {
    ("ext4_super_block", "s_reserved_pad", "0x176"):
        "documentation error at v5.2 and v5.15 (super.rst:330 at v5.2, :330 at v5.15): lists s_reserved_pad as a __le16 "
        "at 0x176 and has no row for s_encryption_level; fs/ext4/ext4.h declares s_encryption_level (__u8) at 374 "
        "and s_reserved_pad (__u8) at 375 (ext4.h:1278-1279 at v5.2, :1387-1388 at v5.15)",
    ("ext4_super_block", "s_wtime_hi", "0x275"):
        "documentation error at v5.2 (super.rst:448-452): the row at 0x275 is named s_wtime_hi a second time but "
        "describes s_mtime (its text: Upper 8 bits of the s_mtime field); fs/ext4/ext4.h:1310-1311 declares "
        "s_wtime_hi at 628 (0x274) and s_mtime_hi at 629 (0x275)",
}

PRELUDE = """\
typedef signed char __s8; typedef unsigned char __u8;
typedef short __s16; typedef unsigned short __u16;
typedef int __s32; typedef unsigned int __u32;
typedef long long __s64; typedef unsigned long long __u64;
typedef __u16 __le16; typedef __u32 __le32; typedef __u64 __le64;
typedef __u16 __be16; typedef __u32 __be32; typedef __u64 __be64;
typedef __u8 u8; typedef __u16 u16; typedef __u32 u32; typedef __u64 u64;
typedef __s8 s8; typedef __s16 s16; typedef __s32 s32; typedef __s64 s64;
#define __packed __attribute__((packed))
#define __bitwise
#define __force
#define __user
#define __nonstring
#define __counted_by(x)
"""


class Fail(Exception):
    pass


class Missing(Fail):
    """A file or directory that is not in the tree at the tag."""


def die(msg):
    sys.stderr.write("struct_fields_ext4: FAIL: %s\n" % msg)
    sys.exit(2)


# --- source access -------------------------------------------------------------------------------
class Source:
    """Tree at <root>/<name>/<tag> when it exists, else files read with git show into a temp dir."""

    def __init__(self, root, name, tag, tmp):
        self.name, self.tag = name, tag
        d = os.path.join(root, name, tag)
        self.git = None
        populated = os.path.isdir(d) and any(e != ".git" for e in os.listdir(d))
        if populated and not os.path.exists(os.path.join(d, ".git")):
            self.root = self.spill = d
            return
        self.git = find_checkout(root, name, tag)
        if not self.git and not populated:
            raise Fail("no tree %s with files, and no git checkout of %s under %s has tag %s" % (d, name, root, tag))
        # a sparse or empty tree: what is not on disk is read with git at the tag and written to a temporary directory
        self.spill = os.path.join(tmp, name + "-" + tag)
        os.makedirs(self.spill, exist_ok=True)
        self.root = d if populated else self.spill

    def fetch(self, rel):
        """Make rel exist under self.root; return its absolute path."""
        p = os.path.join(self.root, rel)
        if os.path.exists(p):
            return p
        p = os.path.join(self.spill, rel)
        if os.path.exists(p):
            return p
        if not self.git:
            raise Missing("missing expected file %s:%s" % (self.name, rel))
        r = subprocess.run(["git", "-C", self.git, "show", "%s:%s" % (self.tag, rel)],
                           capture_output=True)
        if r.returncode:
            err = r.stderr.decode(errors="replace").strip()
            gone = "does not exist in" in err or "exists on disk, but not in" in err
            raise (Missing if gone else Fail)("missing expected file %s:%s at %s (git show: %s)"
                                              % (self.name, rel, self.tag, err))
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "wb") as f:
            f.write(r.stdout)
        return p

    def listdir(self, rel):
        d = os.path.join(self.root, rel)
        if os.path.isdir(d):
            return sorted(os.listdir(d))
        if not self.git:
            raise Missing("missing directory %s:%s" % (self.name, rel))
        r = subprocess.run(["git", "-C", self.git, "ls-tree", "--name-only", self.tag,
                            rel.rstrip("/") + "/"], capture_output=True, text=True)
        if r.returncode:
            raise Fail("git ls-tree %s:%s failed: %s" % (self.tag, rel, r.stderr.strip()))
        if not r.stdout.strip():
            raise Missing("missing directory %s:%s at %s" % (self.name, rel, self.tag))
        return sorted(os.path.basename(x) for x in r.stdout.split())

    def read(self, rel):
        with open(self.fetch(rel), encoding="utf-8", errors="replace", newline="") as f:
            return f.read()


# --- worker: parse one file with libclang --------------------------------------------------------
def worker(spec):
    import clang.cindex as ci
    path = spec["path"]
    args = ["-x", "c", "-std=gnu11", "-target", "x86_64-pc-linux-gnu", "-D__KERNEL__"
            if spec["kernel"] else "-DEXT2_FS_PARSE", "-ferror-limit=0", "-w",
            "-nostdinc", "-include", spec["prelude"], "-I", spec["stub"]]
    for inc in spec["incs"]:
        args += ["-I", inc]
    idx = ci.Index.create()
    tu = idx.parse(path, args=args, options=ci.TranslationUnit.PARSE_SKIP_FUNCTION_BODIES)
    mainp = os.path.normcase(os.path.realpath(path))
    diags = []
    for d in tu.diagnostics:
        if d.severity >= 3 and d.location.file:
            diags.append((os.path.normcase(os.path.realpath(d.location.file.name)),
                          d.location.line, d.spelling))
    out = []
    seen = set()

    def flatten(t, base, prefix, acc):
        for f in t.get_fields():
            if f.is_bitfield():
                raise Fail("bit-field %s in %s" % (f.spelling, prefix))
            off = f.get_field_offsetof()
            if off < 0:
                raise Fail("no offset for %s.%s" % (prefix, f.spelling))
            ft = f.type
            canon = ft.get_canonical()
            size = ft.get_size()
            decl = canon.get_declaration()
            comp = [prefix, f.spelling] if f.spelling else [prefix]
            path_ = ".".join(comp)
            if ft.kind == ci.TypeKind.INVALID or canon.kind == ci.TypeKind.INVALID:
                raise Fail("unresolved type for %s" % path_)
            if canon.kind == ci.TypeKind.RECORD and decl.kind in (ci.CursorKind.STRUCT_DECL,
                                                                  ci.CursorKind.UNION_DECL):
                if not decl.is_definition():
                    raise Fail("incomplete type for %s" % path_)
                flatten(canon, base + off, path_, acc)
                continue
            flex = False
            if canon.kind == ci.TypeKind.INCOMPLETEARRAY:
                flex, size = True, 0
            elif size < 0:
                raise Fail("no size for %s" % path_)
            acc.append({"path": path_, "offset": (base + off) // 8, "bit": (base + off) % 8,
                        "size": size, "type": ft.spelling, "flex": flex,
                        "ptr": canon.kind == ci.TypeKind.POINTER or (
                            canon.kind in (ci.TypeKind.CONSTANTARRAY, ci.TypeKind.INCOMPLETEARRAY)
                            and canon.element_type.get_canonical().kind == ci.TypeKind.POINTER),
                        "line": f.location.line,
                        "file": os.path.normcase(os.path.realpath(f.location.file.name))
                        if f.location.file else ""})

    def walk(c):
        for ch in c.get_children():
            if ch.kind == ci.CursorKind.STRUCT_DECL and ch.is_definition() and ch.spelling \
                    and "unnamed" not in ch.spelling and "anonymous" not in ch.spelling and ch.location.file \
                    and os.path.normcase(os.path.realpath(ch.location.file.name)) == mainp:
                key = (ch.spelling, ch.location.line)
                if key not in seen:
                    seen.add(key)
                    ext = ch.extent
                    bad = [d for d in diags if d[0] == mainp and ext.start.line <= d[1] <= ext.end.line]
                    rec = {"name": ch.spelling, "line": ch.location.line,
                           "end": ext.end.line, "diags": [b[2] for b in bad], "fields": [],
                           "size": ch.type.get_size(), "error": ""}
                    try:
                        flatten(ch.type, 0, ch.spelling, rec["fields"])
                    except Fail as e:
                        rec["error"] = str(e)
                    out.append(rec)
            if ch.kind in (ci.CursorKind.STRUCT_DECL, ci.CursorKind.UNION_DECL):
                walk(ch)

    walk(tu.cursor)
    json.dump({"structs": out, "ndiag": len(diags)}, sys.stdout)


# --- driver --------------------------------------------------------------------------------------
def run_file(src, rel, stubdir, prelude, incs, kernel, deadline):
    path = src.fetch(rel)
    left = deadline - time.monotonic()
    if left <= 0:
        raise Fail("total time limit of %d s exceeded before %s" % (TOTAL_LIMIT, rel))
    spec = {"path": path, "stub": stubdir, "prelude": prelude, "incs": incs, "kernel": kernel}
    try:
        r = subprocess.run([sys.executable, "-I", os.path.abspath(__file__), "--worker",
                            json.dumps(spec)], capture_output=True, text=True,
                           timeout=min(FILE_LIMIT, left))
    except subprocess.TimeoutExpired:
        raise Fail("parse of %s exceeded the time limit (%d s per file, %d s in total)"
                   % (rel, FILE_LIMIT, TOTAL_LIMIT))
    if r.returncode:
        raise Fail("parse of %s failed: %s" % (rel, (r.stderr or r.stdout).strip()[-600:]))
    return json.loads(r.stdout)


def make_stubs(src, files, tmp, tag):
    """Empty stub for every #include that does not resolve to a file beside the includer."""
    d = os.path.join(tmp, "stub-" + tag)
    os.makedirs(d, exist_ok=True)
    pat = re.compile(r'^\s*#\s*include\s*[<"]([^>"]+)[>"]', re.M)
    for rel in files:
        text = src.read(rel)
        base = os.path.dirname(rel)
        for inc in pat.findall(text):
            if os.path.exists(os.path.join(src.root, base, inc)):
                continue
            p = os.path.join(d, inc)
            if not os.path.exists(p):
                os.makedirs(os.path.dirname(p), exist_ok=True)
                open(p, "w").close()
    return d


def collect_linux(src, tmp, deadline):
    files = [f for f in src.listdir("fs/ext4") if f.endswith((".c", ".h"))]
    rels = ["fs/ext4/" + f for f in files]
    for rel in LINUX_REQUIRED:
        if rel not in rels:
            if rel in LINUX_LATE_FILES:
                must_be_absent_ok(src.tag, REQUIRED_FROM[("linux", rel)], "linux:" + rel)
                ABSENT.append(absent_row(src.tag, "linux", rel, rel, REQUIRED_FROM[("linux", rel)]))
                continue
            raise Fail("missing expected file linux:%s" % rel)
    for rel in rels:
        src.fetch(rel)
    stub = make_stubs(src, rels, tmp, "linux")
    prelude = os.path.join(tmp, "prelude.h")
    with open(prelude, "w") as f:
        f.write(PRELUDE)
    # text pass: the files that mention a little-endian on-disk type
    le = re.compile(r"\b__le(16|32|64)\b")
    narrowed = [r for r in rels if le.search(src.read(r))]
    for rel in LINUX_REQUIRED:
        if rel not in narrowed and rel not in LINUX_LATE_FILES:
            raise Fail("text pass did not select expected file linux:%s" % rel)
    incs = [os.path.join(src.root, "fs/ext4")]
    results = {}
    for rel in narrowed:
        results[rel] = run_file(src, rel, stub, prelude, incs, True, deadline)
    return narrowed, results


def collect_e2fs(src, tmp, deadline):
    for rel in E2FS_FILES:
        src.fetch(rel)
    stub = os.path.join(tmp, "stub-e2fs")
    os.makedirs(os.path.join(stub, "ext2fs"), exist_ok=True)
    with open(os.path.join(stub, "ext2fs", "ext2_types.h"), "w") as f:
        f.write("")
    prelude = os.path.join(tmp, "prelude-e2fs.h")
    with open(prelude, "w") as f:
        f.write(PRELUDE)
    for rel in E2FS_FILES:
        for inc in re.findall(r'^\s*#\s*include\s*[<"]([^>"]+)[>"]', src.read(rel), re.M):
            p = os.path.join(stub, inc)
            if not os.path.exists(p):
                os.makedirs(os.path.dirname(p), exist_ok=True)
                open(p, "w").close()
    results = {}
    for rel in E2FS_FILES:
        results[rel] = run_file(src, rel, stub, prelude, [os.path.join(src.root, "lib")],
                                False, deadline)
    return results


def struct_has_le(rec, le_names):
    return any(re.search(r"\b__le(16|32|64)\b", f["type"]) for f in rec["fields"])


def build_rows(src_name, results, wanted, extras_ok, rel_of):
    """rows for the wanted struct names; returns rows, structs added, structs skipped."""
    rows, added, skipped = [], [], []
    found = {}
    for rel, res in results.items():
        for rec in res["structs"]:
            found.setdefault(rec["name"], []).append((rel, rec))
    return rows, added, skipped, found


def relref(src, name, absfile, line):
    rp = os.path.normcase(os.path.realpath(src.root))
    ap = os.path.normcase(absfile)
    if not ap.startswith(rp + os.sep):
        raise Fail("field location outside the tree: %s" % absfile)
    rel = os.path.relpath(ap, rp).replace(os.sep, "/")
    # restore original case of the path from the tree
    return "%s:%s:%d" % (name, rel, line)


def true_case(src, relpath):
    """Path inside the tree with the case the file system reports."""
    cur = src.root
    out = []
    for part in relpath.split("/"):
        for e in os.listdir(cur):
            if e.lower() == part.lower():
                out.append(e)
                cur = os.path.join(cur, e)
                break
        else:
            raise Fail("cannot map %s" % relpath)
    return "/".join(out)


def struct_rows(src, group_prefix, rec, notes_extra=""):
    rows = []
    for f in rec["fields"]:
        if f["bit"]:
            raise Fail("unaligned field %s" % f["path"])
        ref = relref(src, src.name, f["file"], f["line"])
        name, rel, line = ref.split(":")[0], ref.split(":")[1], ref.split(":")[2]
        rel = true_case(src, rel)
        val = "%d:%d" % (f["offset"], f["size"])
        notes = f["type"] + ("; flexible array member: offset fixed, length variable (size 0 here)" if f["flex"] else "") + notes_extra
        if rec["name"] in ("ext4_inode", "ext2_inode_large") and f["offset"] >= 128:
            end = f["offset"] + f["size"]
            notes += ("; offset >= 128: exists only when 128 + i_extra_isize >= %d (EXT4_FITS_IN_INODE), "
                      "i.e. the inode is larger than 128 bytes" % end)
        rows.append((f["path"], group_prefix + rec["name"], val,
                     "%s:%s:%s" % (name, rel, line), "parsed", notes))
    return rows


# --- documentation self-check --------------------------------------------------------------------
def parse_doc_tables(text):
    """Yield (start_line, header, rows) for list-tables whose first header cell is Offset."""
    lines = text.split("\n")
    i = 0
    while i < len(lines):
        if lines[i].startswith(".. list-table::"):
            j = i + 1
            rows, cur = [], None
            start = i + 1
            while j < len(lines) and (lines[j].strip() == "" or lines[j].startswith("   ")):
                ln = lines[j]
                m = re.match(r"^   \* - (.*)$", ln)
                m2 = re.match(r"^     - ?(.*)$", ln)
                if m:
                    cur = [[m.group(1).strip()]]
                    rows.append((j + 1, cur))
                elif m2 and cur is not None:
                    cur.append([m2.group(1).strip()])
                elif cur is not None and ln.strip():
                    cur[-1].append(ln.strip())
                j += 1
            if rows and rows[0][1][0][0].lower().startswith("offset"):
                yield start, rows
            i = j
        else:
            i += 1


def doc_check(src, linux_structs, report):
    """Compare documented offsets with the struct offsets; returns mismatch count (unexplained)."""
    docdir = "Documentation/filesystems/ext4"
    files = [f for f in src.listdir(docdir) if f.endswith(".rst")]
    by_struct_field = {}
    for sname, rec in linux_structs.items():
        d = {}
        for f in rec["fields"]:
            parts = f["path"].split(".")[1:]
            d.setdefault(parts[-1], []).append((".".join(parts), f["offset"]))
            if len(parts) > 1:
                d.setdefault(".".join(parts), []).append((".".join(parts), f["offset"]))
        by_struct_field[sname] = d
    names_sorted = sorted(by_struct_field, key=len, reverse=True)
    compared = {}
    mism = 0
    unmatched = []
    per_doc = {}
    for fn in files:
        rel = docdir + "/" + fn
        text = src.read(rel)
        lines = text.split("\n")
        for start, rows in parse_doc_tables(text):
            hdr = rows[0][1]
            body = rows[1:]
            # struct named in the preceding text
            ctx = "\n".join(lines[max(0, start - 14):start])
            cand = None
            best = -1
            for sname in names_sorted:
                for m in re.finditer(r"(?<![A-Za-z0-9_])" + re.escape(sname) + r"(?![A-Za-z0-9_])", ctx):
                    if m.start() > best:
                        best, cand = m.start(), sname
            for lno, cells in body:
                if len(cells) < 3:
                    continue
                off = " ".join(cells[0]).strip()
                nm = " ".join(cells[2]).strip().replace("\\_", "_")   # rst escapes underscores in field names (v5.x)
                if not re.fullmatch(r"0x[0-9A-Fa-f]+", off):
                    continue
                key = re.sub(r"\[.*", "", nm).strip().lstrip(".").split()[0] if nm else ""
                if not key:
                    continue
                offv = int(off, 16)
                tries = [cand] if cand else []
                hit = None
                for s in tries:
                    if key in by_struct_field[s]:
                        hit = s
                        break
                if hit is None:
                    unmatched.append("%s:%d %s (table context %s)" % (rel, lno, nm, cand))
                    continue
                opts = by_struct_field[hit][key]
                ok = any(o == offv for _, o in opts)
                compared[(hit, key)] = compared.get((hit, key), 0) + 1
                per_doc[rel] = per_doc.get(rel, 0) + 1
                if not ok:
                    ex = DOC_EXPLAINED.get((hit, key)) or DOC_EXPLAINED_AT.get((hit, key, off))
                    msg = "%s:%d %s.%s documented offset %s, struct offset %s" % (
                        rel, lno, hit, key, off, ",".join(str(o) for _, o in opts))
                    if ex:
                        report.append("EXPLAINED " + msg + " -- " + ex)
                    else:
                        report.append("MISMATCH " + msg)
                        mism += 1
    report.append("doc fields compared: %d (per file: %s)" % (
        sum(compared.values()), ", ".join("%s=%d" % (k.split("/")[-1], v)
                                         for k, v in sorted(per_doc.items()))))
    report.append("doc rows not matched to a struct field (informational): %d" % len(unmatched))
    for u in unmatched:
        report.append("  unmatched " + u)
    return mism, sum(compared.values())


# ---------------------------------------------------------------- tags, list file (same block in the six on-disk anchor extractors)
PINNED = {"linux": "v7.3", "e2fsprogs": "v1.47.4"}
LIST_HEADER = ["item", "group", "value", "key", "ref", "how", "notes"]


def tag_key(tag):
    """Sort key of a release tag (v2.6.28, v5.2, v1.47.4): its first four numbers."""
    n = [int(x) for x in re.findall(r"\d+", tag)]
    return tuple((n + [0, 0, 0, 0])[:4])


def find_checkout(root, name, tag):
    """A git checkout of source `name` that has `tag`: the directory of the tag first, then the others (a tag directory
    may be an empty repository); None when no checkout has it."""
    base = os.path.join(root, name)
    cands = [os.path.join(base, tag)] + [os.path.join(base, d) for d in (sorted(os.listdir(base)) if os.path.isdir(base) else [])]
    for g in cands:
        if os.path.exists(os.path.join(g, ".git")) and subprocess.run(
                ["git", "-C", g, "rev-parse", "-q", "--verify", tag + "^{commit}"], capture_output=True).returncode == 0:
            return g
    return None


def tag_exists(root, name, tag):
    return os.path.isdir(os.path.join(root, name, tag)) or find_checkout(root, name, tag) is not None


def tags_from_args(a):
    """Resolve --at-tag (TAG, or NAME=TAG[,NAME=TAG] with NAME linux or e2fsprogs) over --linux-tag/--e2fsprogs-tag.
    A bare TAG applies to every source that has that tag; the other source keeps its own tag. Returns {name: tag}."""
    tags = {"linux": a.linux_tag, "e2fsprogs": a.e2fsprogs_tag}
    for part in (a.at_tag or "").split(","):
        if not part.strip():
            continue
        name, _, tag = part.strip().rpartition("=")
        names = [name] if name else [n for n in PINNED if tag_exists(a.src_root, n, tag)]
        if not names or any(n not in PINNED for n in names) or not all(tag_exists(a.src_root, n, tag) for n in names):
            raise Fail("--at-tag %s: no such source or tag under %s" % (part, a.src_root))
        for n in names:
            tags[n] = tag
    return tags


def absent_row(tag, source, path, group, required_from):
    """The one row for an input that the extractor declares as required only from `required_from` and that is not at `tag`."""
    item, value = "not present at " + tag, "%s:%s" % (source, path)
    # the ref has no file to point at: it is the row's own key with spaces made "_", which the citation check accepts as an anchor key
    return (item, group, value, re.sub(r"\s+", "_", "%s|%s|%s" % (item, group, value)), "absent",
            "input declared as required from %s; not read at %s" % (required_from, tag))


def must_be_absent_ok(tag, required_from, what):
    """True when `what` may be absent at `tag` (before its declared tag); raises Fail when it was required there."""
    if tag_key(tag) < tag_key(required_from):
        return True
    raise Fail("%s is required from %s and is missing at %s" % (what, required_from, tag))


def write_list(path, rows, tags):
    """Write the list: header item group value key ref how notes. `rows` are (item, group, value, ref, how, notes).
    A ref into a source at a tag other than the pinned one gets @tag. Rows with one key from one source are merged (the first
    ref stays, the others go to notes); one key from two sources is a failure (the extractor must give them different groups).
    The file is read back and checked (header, 7 cells, key = item|group|value, keys unique). Returns the row count."""
    def clean(s):
        return re.sub(r"[\t\r\n]+", " ", str(s))
    out, by_key = [], {}
    for item, group, value, ref, how, notes in rows:
        item, group, value, ref, how, notes = (clean(x) for x in (item, group, value, ref, how, notes))
        m = re.match(r"^(linux|e2fsprogs):", ref)
        if m and "@" not in ref and tags[m.group(1)] != PINNED[m.group(1)]:
            ref += "@" + tags[m.group(1)]
        key = "%s|%s|%s" % (item, group, value)
        if key in by_key:
            first = by_key[key]
            if first[4].split(":")[0] != ref.split(":")[0]:
                raise Fail("duplicate key %r from two sources (%s, %s)" % (key, first[4], ref))
            first[6] = (first[6] + "; " if first[6] else "") + "also " + ref
            continue
        by_key[key] = [item, group, value, key, ref, how, notes]
        out.append(by_key[key])
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\t".join(LIST_HEADER) + "\n")
        for r in out:
            f.write("\t".join(r) + "\n")
    with open(path, encoding="utf-8", newline="") as f:
        lines = f.read().split("\n")
    seen = set()
    if lines[0].split("\t") != LIST_HEADER or lines[-1] != "" or len(lines) - 2 != len(out):
        raise Fail("%s: read-back differs from what was written" % path)
    for n, line in enumerate(lines[1:-1], 2):
        c = line.split("\t")
        if len(c) != 7 or c[3] != "|".join(c[:3]) or c[3] in seen:
            raise Fail("%s:%d: bad row or duplicate key after write: %r" % (path, n, line))
        seen.add(c[3])
    return len(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src-root", default=os.environ.get("CORPUS_SRC")
                    or os.path.join(os.path.expanduser("~"), ".cache", "corpus-src"))
    ap.add_argument("--linux-tag", default=PINNED["linux"])
    ap.add_argument("--e2fsprogs-tag", default=PINNED["e2fsprogs"])
    ap.add_argument("--at-tag", help="TAG, or NAME=TAG[,NAME=TAG] (NAME linux or e2fsprogs): run at that release")
    ap.add_argument("--out", default=".corpus-work/ext4/lists/on-disk/struct-fields-ext4.tsv")
    ap.add_argument("--log-extra")
    a = ap.parse_args()
    t0 = time.monotonic()
    deadline = t0 + TOTAL_LIMIT
    report = []
    try:
        import clang.cindex  # noqa: F401
    except Exception as e:
        die("libclang not importable: %s" % e)
    with tempfile.TemporaryDirectory(prefix="sfe4-") as tmp:
        try:
            tags = tags_from_args(a)
            a.linux_tag, a.e2fsprogs_tag = tags["linux"], tags["e2fsprogs"]
            lsrc = Source(a.src_root, "linux", a.linux_tag, tmp)
            esrc = Source(a.src_root, "e2fsprogs", a.e2fsprogs_tag, tmp)
            narrowed, lres = collect_linux(lsrc, tmp, deadline)
            eres = collect_e2fs(esrc, tmp, deadline)
            rows = []
            problems = []
            # ---- linux
            lfound = {}
            for rel, res in lres.items():
                for rec in res["structs"]:
                    lfound.setdefault(rec["name"], []).append((rel, rec))
            required = {}
            for rel, names in LINUX_REQUIRED.items():
                if rel in LINUX_LATE_FILES and rel not in lres:
                    continue
                for n in names:
                    hits = [r for (fr, r) in lfound.get(n, []) if fr == rel]
                    if not hits and n in LINUX_LATE_STRUCTS:
                        must_be_absent_ok(a.linux_tag, REQUIRED_FROM[("linux", n)], "struct %s in linux:%s" % (n, rel))
                        ABSENT.append(absent_row(a.linux_tag, "linux", rel + "#" + n, n, REQUIRED_FROM[("linux", n)]))
                        continue
                    if len(hits) != 1:
                        raise Fail("struct %s not found exactly once in linux:%s (%d)"
                                   % (n, rel, len(hits)))
                    rec = hits[0]
                    if rec["error"] or rec["diags"] or not rec["fields"]:
                        raise Fail("struct %s in linux:%s did not resolve: %s %s" % (
                            n, rel, rec["error"], rec["diags"][:3]))
                    required[n] = rec
            for n, sz in LINUX_SIZES.items():
                if n not in required and n in LINUX_LATE_STRUCTS:
                    continue
                if n == "ext4_inode" and not any(f["path"].endswith(".i_projid") for f in required[n]["fields"]):
                    sz = 156   # before i_projid (v4.5) the struct ends at i_extra_isize + i_checksum_hi + extra times
                if required[n]["size"] != sz:
                    raise Fail("size of struct %s is %d, expected %d" % (n, required[n]["size"], sz))
            for rec in required.values():
                rows += struct_rows(lsrc, "", rec)
            # extras: structs with __le fields found by the text pass, not required
            extras, skipped = [], []
            text_le = {}
            for rel in narrowed:
                txt = lsrc.read(rel)
                for m in re.finditer(r"^struct\s+(\w+)\s*\{", txt, re.M):
                    end = txt.find("\n};", m.end())
                    body = txt[m.end():end if end > 0 else len(txt)]
                    if re.search(r"\b__le(16|32|64)\b", body):
                        text_le.setdefault(m.group(1), rel)
            ast_le = {}
            for rel, res in lres.items():
                for rec in res["structs"]:
                    if rec["name"] in required:
                        continue
                    ok = not rec["error"] and not rec["diags"] and rec["fields"]
                    if ok and any(f["ptr"] for f in rec["fields"]):
                        skipped.append("%s (%s:%d): has pointer fields, in-memory" % (
                            rec["name"], rel, rec["line"]))
                    elif ok and struct_has_le(rec, None):
                        ast_le[rec["name"]] = (rel, rec)
                        extras.append("%s (%s:%d)" % (rec["name"], rel, rec["line"]))
                    elif rec["name"] in text_le and text_le[rec["name"]] == rel:
                        skipped.append("%s (%s:%d): %s" % (
                            rec["name"], rel, rec["line"],
                            rec["error"] or ("diagnostic: " + "; ".join(rec["diags"][:2]))
                            if (rec["error"] or rec["diags"]) else "no fields"))
            missing_text = [n for n in text_le if n not in required and n not in ast_le
                            and not any(s.startswith(n + " ") for s in skipped)]
            if missing_text:
                raise Fail("structs with __le members seen by text pass but not by the parser: %s"
                           % ", ".join(sorted(missing_text)))
            for n, (rel, rec) in sorted(ast_le.items()):
                rows += struct_rows(lsrc, "", rec)
            # ---- e2fsprogs
            efound = {}
            for rel, res in eres.items():
                for rec in res["structs"]:
                    efound.setdefault(rec["name"], []).append((rel, rec))
            for n in E2FS_EXCLUDE:
                if n not in efound:
                    # the exclude list names structs of the current release; older headers lack some of them
                    print("NOTE: excluded e2fsprogs struct %s is not in the headers at %s" % (n, a.e2fsprogs_tag),
                          file=sys.stderr)
            e_used = []
            for n, hits in sorted(efound.items()):
                if n in E2FS_EXCLUDE:
                    continue
                if len(hits) != 1:
                    raise Fail("e2fsprogs struct %s defined %d times" % (n, len(hits)))
                rel, rec = hits[0]
                if rec["error"] or rec["diags"] or not rec["fields"]:
                    raise Fail("e2fsprogs struct %s in %s did not resolve: %s %s" % (
                        n, rel, rec["error"], rec["diags"][:3]))
                rows += struct_rows(esrc, "e2fsprogs:", rec)
                e_used.append(n)
            for n, sz in E2FS_SIZES.items():
                if n not in e_used and n in E2FS_LATE_STRUCTS:
                    must_be_absent_ok(a.e2fsprogs_tag, REQUIRED_FROM[("e2fsprogs", n)], "e2fsprogs struct %s" % n)
                    ABSENT.append(absent_row(a.e2fsprogs_tag, "e2fsprogs", "lib/ext2fs/ext2_fs.h#" + n, "e2fsprogs:" + n,
                                             REQUIRED_FROM[("e2fsprogs", n)]))
                    continue
                if n not in e_used:
                    raise Fail("expected e2fsprogs struct %s missing" % n)
                if n == "mmp_struct" and efound[n][0][1]["size"] != sz and \
                        efound[n][0][1]["size"] == sum(f["size"] for f in efound[n][0][1]["fields"]):
                    # the first MMP header (e2fsprogs v1.41.x) is the plain 120-byte field list, not yet padded to 1024
                    print("NOTE: e2fsprogs mmp_struct at %s is the unpadded %d-byte form (sum of its fields)"
                          % (a.e2fsprogs_tag, efound[n][0][1]["size"]), file=sys.stderr)
                    continue
                if efound[n][0][1]["size"] != sz:
                    raise Fail("e2fsprogs size of struct %s is %d, expected %d"
                               % (n, efound[n][0][1]["size"], sz))
            # ---- documentation self-check
            try:
                lsrc.listdir("Documentation/filesystems/ext4")
                have_doc = True
            except Missing:
                have_doc = False
                must_be_absent_ok(a.linux_tag, REQUIRED_FROM[("linux", "Documentation/filesystems/ext4")],
                                  "linux:Documentation/filesystems/ext4")
                ABSENT.append(absent_row(a.linux_tag, "linux", "Documentation/filesystems/ext4", "Documentation/filesystems/ext4",
                                         REQUIRED_FROM[("linux", "Documentation/filesystems/ext4")]))
                print("NOTE: linux:Documentation/filesystems/ext4/*.rst is not present at %s: the documentation check is not "
                      "run (the sizes and the text pass are the self-check)" % a.linux_tag, file=sys.stderr)
            if have_doc:
                mism, ncmp = doc_check(lsrc, required, report)
                if mism:
                    raise Fail("%d unexplained documentation offset mismatches" % mism)
                if ncmp < DOC_MIN_COMPARED:
                    raise Fail("documentation check compared only %d fields" % ncmp)
            else:
                mism = 0
            if mism:
                problems.append("%d unexplained documentation offset mismatches" % mism)
            # ---- write
            rows.sort(key=lambda r: (r[1], r[0]))
            seen = set()
            for r in rows:
                k = (r[1], r[0])
                if k in seen:
                    raise Fail("duplicate row %s" % (k,))
                seen.add(k)
            n_rows = write_list(a.out, rows + ABSENT, tags)
            if n_rows != len(rows) + len(ABSENT):
                raise Fail("self-check: wrote %d rows from %d" % (n_rows, len(rows) + len(ABSENT)))
            report.append("rows: %d (+ %d not-present rows)" % (len(rows), len(ABSENT)))
            report.append("linux structs: %d required, %d added by text pass: %s" % (
                len(required), len(ast_le), ", ".join(extras) or "none"))
            report.append("linux structs with __le members skipped (not resolvable on-disk "
                          "layouts): %d" % len(skipped))
            for s in skipped:
                report.append("  skipped " + s)
            report.append("e2fsprogs structs: %d (excluded: %s)" % (
                len(e_used), ", ".join("%s [%s]" % kv for kv in E2FS_EXCLUDE.items())))
            report.append("files parsed: linux %d (%s); e2fsprogs %d"
                          % (len(narrowed), ", ".join(narrowed), len(E2FS_FILES)))
            report.append("elapsed: %.1f s" % (time.monotonic() - t0))
            if problems:
                raise Fail("; ".join(problems))
        except Fail as e:
            report.append("FAIL: %s" % e)
            sys.stderr.write("\n".join(report) + "\n")
            if a.log_extra:
                with open(a.log_extra, "w") as f:
                    f.write("\n".join(report) + "\n")
            die(str(e))
    sys.stderr.write("\n".join(report) + "\n")
    if a.log_extra:
        with open(a.log_extra, "w") as f:
            f.write("\n".join(report) + "\n")
    sys.stderr.write("self-check: PASS\n")


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "--worker":
        try:
            worker(json.loads(sys.argv[2]))
        except Exception as e:
            sys.stderr.write("worker error: %r\n" % (e,))
            sys.exit(3)
    else:
        main()
