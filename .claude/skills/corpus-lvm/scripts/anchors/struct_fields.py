#!/usr/bin/env python3
"""Anchor list: fields of the packed on-disk C structs of the LVM2 stack (lvm2 + Linux dm/md targets).

Run (needs the venv with libclang):
    ~/.venvs/corpus/Scripts/python.exe -I struct_fields.py [--src-root DIR] [--at-tag NAME=TAG[,NAME=TAG]] --out struct-fields.tsv
--src-root defaults to $CORPUS_SRC, else ~/.cache/corpus-src. NAME is lvm2 or linux. Tree read from
<src-root>/<name>/<tag>/<path>, else `git show <tag>:<path>` in a git checkout under <src-root>/<name>/.
Columns: item group value key ref how notes. Field row: group=field, value=OFFSET:SIZE (bytes, exact; bitfields: byte
of the first bit, size of the storage unit, notes give bit offset/width). Row group "(sizeof)" value 0:SIZE is the
struct size. Linux groups are prefixed "linux:". Nested named structs/unions give `outer.inner` rows; anonymous ones
are flattened. Flexible arrays have size 0 and a note.
Method: each struct is cut out of the source by text (brace matching), the object-like #defines of its file (and of
EXTRA_DEFINES files) are prepended, and libclang parses it for layout (macros expand to numbers; struct_group,
__packed, __aligned are defined). Self-checks (exit 1 on mismatch): (1) per struct, the number of top-level
declarations in the body (text scan of `;` at depth 0) equals the number of direct members clang saw;
(2) sizeof matches EXPECT_SIZE where the source states a size; (3) the line in `ref` contains the field name.
Exit non-zero on a missing file/struct, a parse error, a timeout or a self-check mismatch.
Items declared in SPEC with a required-from tag and absent before it give one "not present at <tag>" row.
"""
import argparse, os, re, subprocess, sys, time

TOTAL_S = 600
T0 = time.time()
DEFAULT_TAGS = {"lvm2": "v2_03_44", "linux": "v7.3"}

PRELUDE = """typedef signed char int8_t; typedef unsigned char uint8_t; typedef short int16_t; typedef unsigned short uint16_t;
typedef int int32_t; typedef unsigned int uint32_t; typedef long long int64_t; typedef unsigned long long uint64_t;
typedef unsigned char __u8, u8; typedef unsigned short __u16, u16; typedef unsigned int __u32, u32; typedef unsigned long long __u64, u64;
typedef signed char __s8, s8; typedef short __s16, s16; typedef int __s32, s32; typedef long long __s64, s64;
typedef unsigned short __le16, __be16; typedef unsigned int __le32, __be32; typedef unsigned long long __le64, __be64;
typedef unsigned long long sector_t, dm_block_t, dm_cblock_t;
typedef struct { unsigned char b[16]; } uuid_t;
typedef __le64 commit_id_t;  /* dm-integrity.c typedef */
#define SECTOR_SHIFT 9
#define __LITTLE_ENDIAN 1234
#define __BIG_ENDIAN 4321
#define __BYTE_ORDER 1234
#define __packed __attribute__((packed))
#define __aligned(x) __attribute__((aligned(x)))
#define struct_group(NAME, ...) struct { __VA_ARGS__ } NAME;
"""

# (source, path, structs emitted, aux structs parsed first as path-qualified "name@path", required-from tag)
SPEC = [
    ("lvm2", "lib/label/label.h", ["label_header"], [], None),
    ("lvm2", "lib/format_text/format-text.h", ["disk_locn"], [], None),
    ("lvm2", "lib/format_text/layout.h", ["pv_header_extension", "pv_header", "raw_locn", "mda_header"],
     ["disk_locn@lib/format_text/format-text.h"], None),
    ("linux", "drivers/md/dm-thin-metadata.c", ["thin_disk_superblock", "disk_device_details"], [], "v3.2"),
    ("linux", "drivers/md/persistent-data/dm-btree-internal.h", ["node_header", "btree_node"], [], "v3.2"),
    ("linux", "drivers/md/persistent-data/dm-space-map-common.h",
     ["disk_index_entry", "disk_metadata_index", "disk_sm_root", "disk_bitmap_header"], [], "v3.2"),
    ("linux", "drivers/md/persistent-data/dm-array.c", ["array_block"], [], "v3.9"),
    ("linux", "drivers/md/dm-cache-metadata.c", ["cache_disk_superblock"], [], "v3.9"),
    ("linux", "drivers/md/dm-writecache.c", ["wc_memory_entry", "wc_memory_superblock"], [], "v4.18"),
    ("linux", "drivers/md/dm-integrity.c", ["superblock", "journal_entry", "journal_sector"], [], "v4.12"),
    ("linux", "drivers/md/dm-raid.c", ["dm_raid_superblock"], [], "v3.1"),
    ("linux", "drivers/md/md-bitmap.h", ["bitmap_super_s"], [], None),
    ("linux", "include/uapi/linux/raid/md_p.h",
     ["mdp_device_descriptor_s", "mdp_superblock_s", "mdp_superblock_1", "r5l_payload_header",
      "r5l_payload_data_parity", "r5l_payload_flush", "r5l_meta_block", "ppl_header_entry", "ppl_header"], [], None),
    ("linux", "drivers/md/dm-log.c", ["log_header_disk"], [], None),
    ("linux", "drivers/md/dm-snap-persistent.c", ["disk_header", "disk_exception"], [], None),
]
# a file's #defines come from itself plus these
EXTRA_DEFINES = {
    "drivers/md/dm-cache-metadata.c": ["drivers/md/dm-cache-metadata.h", "drivers/md/dm-cache-policy.h"],
    "lib/format_text/layout.h": ["lib/id/id.h"],
    "drivers/md/dm-raid.c": ["include/uapi/linux/raid/md_p.h"],
    "drivers/md/md-bitmap.h": ["include/uapi/linux/raid/md_p.h"],
}
# text-scan declarations that clang does not see: both arms of an #if/#elif endian split are in the text
DECL_EXTRA = {"mdp_superblock_s": 4}
# sizes the sources state; "<=N" is a bound
EXPECT_SIZE = {
    "label_header": 32, "raw_locn": 24, "disk_locn": 16, "pv_header_extension": 8, "mda_header": 40,
    "thin_disk_superblock": "<=512", "disk_device_details": 24, "node_header": 32, "disk_index_entry": 16,
    "disk_metadata_index": 16 + 16 * 255, "disk_sm_root": 32, "disk_bitmap_header": 16, "array_block": 24,
    "mdp_device_descriptor_s": 128, "mdp_superblock_s": 4096, "mdp_superblock_1": 256, "bitmap_super_s": 256,
    "ppl_header": "<=4096", "r5l_meta_block": 32, "wc_memory_entry": 16, "wc_memory_superblock": 64,
    "log_header_disk": 16, "disk_header": 16, "disk_exception": 16, "cache_disk_superblock": "<=512",
    "superblock": "<=512", "dm_raid_superblock": "<=512", "journal_sector": 512,
}


def die(m):
    print("ERROR: " + m, file=sys.stderr)
    sys.exit(1)


def tagkey(t):
    return [int(x) for x in re.findall(r"\d+", t)]


def find_checkout(root, name):
    d = os.path.join(root, name)
    if os.path.isdir(os.path.join(d, ".git")):
        return d
    for sub in sorted(os.listdir(d)) if os.path.isdir(d) else []:
        if os.path.isdir(os.path.join(d, sub, ".git")):
            return os.path.join(d, sub)
    return None


def read_source(root, name, tag, path):
    """File text, or None when the file is not at the tag; dies when no tree or checkout has the tag."""
    tree = os.path.join(root, name, tag)
    p = os.path.join(tree, *path.split("/"))
    if os.path.isfile(p):
        with open(p, encoding="utf-8", newline="") as f:
            return f.read().replace("\r\n", "\n")
    if os.path.isdir(tree):
        return None
    g = find_checkout(root, name)
    if g is None:
        die("%s at %s: no tree under %s and no git checkout" % (name, tag, root))
    r = subprocess.run(["git", "-C", g, "show", "%s:%s" % (tag, path)], capture_output=True)
    if r.returncode == 0:
        return r.stdout.decode("utf-8").replace("\r\n", "\n")
    return None


def cut_struct(text, name):
    """(snippet text, first line number, top-level declaration count) or None."""
    # same-length copy with comments blanked, used for all brace matching
    clean = re.sub(r"/\*.*?\*/|//[^\n]*", lambda mm: re.sub(r"[^\n]", " ", mm.group(0)), text, flags=re.S)
    m = re.search(r"^[ \t]*(?:typedef[ \t]+)?struct[ \t]+%s[ \t]*\{" % re.escape(name), clean, re.M)
    if not m:
        return None
    i = clean.index("{", m.start())
    depth = 0
    j = i
    while True:
        c = clean[j]
        if c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                break
        j += 1
    k = clean.index(";", j)
    snippet = text[m.start():k + 1].lstrip()
    body = re.sub(r"/\*.*?\*/|//[^\n]*", "", text[i + 1:j], flags=re.S)
    d = p = decls = 0
    for c in body:
        if c == "{":
            d += 1
        elif c == "}":
            d -= 1
        elif c == "(":
            p += 1
        elif c == ")":
            p -= 1
        elif c == ";" and d == 0 and p == 0:
            decls += 1
    return snippet, text.count("\n", 0, m.start()) + 1, decls


def defines_of(text):
    """Single-line object-like #defines as (name, body)."""
    out = []
    for line in re.sub(r"\\\n[ \t]*", " ", text).split("\n"):  # join continuation lines
        m = re.match(r"[ \t]*#[ \t]*define[ \t]+([A-Za-z_]\w*)[ \t]+(.*)$", line)
        if m:
            body = re.sub(r"/\*.*?\*/|/\*.*$|//.*", "", m.group(2)).strip()
            if body:
                out.append("#define %s %s" % (m.group(1), body))
    return out


REC = ("STRUCT_DECL", "UNION_DECL")


def members(ci, rec):
    """(named FIELD_DECLs, anonymous member records without declarator) of a record cursor, in order."""
    kids = list(rec.get_children())
    ref = {f.type.get_declaration().hash for f in kids if f.kind == ci.CursorKind.FIELD_DECL}
    fields = [k for k in kids if k.kind == ci.CursorKind.FIELD_DECL]
    anon = [k for k in kids if k.kind.name in REC and k.is_anonymous() and k.hash not in ref]
    return fields, anon


def walk(ci, rec, base, prefix, rows, top=None):
    """Rows (name, byte offset, size, tc-line, note, leaf) for members of record cursor rec; base in bits.
    top: the nearest enclosing non-anonymous record when rec is an anonymous member (offsets via its type)."""
    fields, anon = members(ci, rec)
    if top is None:
        top = (rec, base)
    for ch in fields:
        t = ch.type
        decl = t.get_declaration()
        if rec is top[0]:
            absb = base + ch.get_field_offsetof()
        else:
            absb = top[1] + top[0].type.get_offset(ch.spelling)
        sz = t.get_size()
        note = ""
        if ch.is_bitfield():
            note = "bitfield: %d bits at bit offset %d" % (ch.get_bitfield_width(), absb)
        elif t.kind == ci.TypeKind.INCOMPLETEARRAY:
            sz = 0
            note = "flexible array member"
        elif sz < 0:
            sz = 0
        name = prefix + ch.spelling
        rows.append((name, absb // 8, sz, ch.location.line, note, ch.spelling))
        inline = decl.kind.name in REC and t.kind.name != "CONSTANTARRAY" and \
            ("unnamed" in t.spelling or "anonymous" in t.spelling)  # type has no tag of its own
        if inline:  # record defined inline in this member: rows `outer.inner`
            walk(ci, decl, absb, name + ".", rows)
    for an in anon:
        walk(ci, an, base, prefix, rows, top)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src-root", default=os.environ.get("CORPUS_SRC") or os.path.join(os.path.expanduser("~"), ".cache", "corpus-src"))
    ap.add_argument("--at-tag", default="")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    tags = dict(DEFAULT_TAGS)
    for kv in filter(None, a.at_tag.split(",")):
        n, _, t = kv.partition("=")
        if n not in tags or not t:
            die("--at-tag: bad item " + kv)
        tags[n] = t
    try:
        import clang.cindex as ci
    except ImportError:
        die("libclang not importable: run with the corpus venv python")
    index = ci.Index.create()
    rows_out = []
    problems = []
    checks = [0, 0, 0]
    for src, path, structs, aux, req in SPEC:
        if time.time() - T0 > TOTAL_S:
            die("timeout (%d s)" % TOTAL_S)
        tag = tags[src]
        pre = "linux:" if src == "linux" else ""
        refp = "%s:%s" % (src, path) + ("@" + tag if tag != DEFAULT_TAGS[src] else "")
        text = read_source(a.src_root, src, tag, path)
        before = bool(req) and tagkey(tag) < tagkey(req)

        def absent(s):
            why = ("required from %s" % req) if before else                 "no REQUIRED_FROM declared; file absent from the cached tree of %s (a partial tree is not proof)" % tag
            rows_out.append((s, pre + "(file)", "", "", refp, "absent", "not present at %s (%s)" % (tag, why)))

        if text is None:
            if not before and tag == DEFAULT_TAGS[src]:
                die("%s missing at %s" % (refp, tag))
            if not before:
                print("WARNING: %s missing at %s (row written, not an error for a non-default tag)" % (refp, tag), file=sys.stderr)
            for s in structs:
                absent(s)
            continue
        defs = defines_of(text)
        for x in EXTRA_DEFINES.get(path, []):
            t2 = read_source(a.src_root, src, tag, x)
            if t2:
                defs += defines_of(t2)
        snippets = []
        for au in aux:
            n, _, ap_ = au.partition("@")
            t2 = read_source(a.src_root, src, tag, ap_)
            c = cut_struct(t2, n) if t2 else None
            if not c:
                die("aux struct %s not in %s" % (n, ap_))
            snippets.append('#line %d "%s"\n%s' % (c[1], ap_, c[0]))
        info = {}
        for s in structs:
            c = cut_struct(text, s)
            if c is None:
                if before:
                    absent(s)
                    continue
                die("struct %s not found in %s" % (s, refp))
            info[s] = c
            snippets.append('#line %d "%s"\n%s' % (c[1], path, c[0]))
        if not info:
            continue
        src_text = PRELUDE + "\n".join(defs) + "\n" + "\n".join(snippets) + "\n"
        if os.environ.get("SF_DUMP"):
            open(os.environ["SF_DUMP"] + "." + os.path.basename(path), "w").write(src_text)
        tu = index.parse("t.c", args=["-x", "c", "-std=gnu11", "-w"], unsaved_files=[("t.c", src_text)])
        errs = [d for d in tu.diagnostics if d.severity >= 3]
        if errs:
            die("parse errors in %s: %s" % (refp, "; ".join(str(e) for e in errs[:4])))
        found = {c.spelling: c for c in tu.cursor.get_children()
                 if c.kind == ci.CursorKind.STRUCT_DECL and c.is_definition()}
        lines = text.split("\n")
        for s in structs:
            if s not in info:
                continue
            cur = found.get(s)
            if cur is None:
                die("clang did not see struct %s in %s" % (s, refp))
            fr = []
            walk(ci, cur, 0, "", fr)
            f_, a_ = members(ci, cur)
            direct = len(f_) + len(a_)
            checks[0] += 1
            if direct != info[s][2] - DECL_EXTRA.get(s, 0):
                problems.append("%s: text declarations %d != clang members %d" % (s, info[s][2], direct))
            size = cur.type.get_size()
            exp = EXPECT_SIZE.get(s)
            if exp is not None:
                checks[1] += 1
                ok = size <= int(exp[2:]) if isinstance(exp, str) else size == exp
                if not ok:
                    problems.append("%s: sizeof %d, source says %s" % (s, size, exp))
            packed = "packed" in info[s][0]
            rows_out.append((s, pre + "(sizeof)", "0:%d" % size, "", "%s:%d" % (refp, info[s][1]), "libclang",
                             "packed" if packed else "not packed: natural alignment (LP64 layout)"))
            for name, off, sz, tline, note, leaf in fr:
                line = info[s][1] + tline - cur.location.line  # t.c line -> source line
                checks[2] += 1
                ln = lines[line - 1] if 0 < line <= len(lines) else ""
                if leaf not in ln and "struct_group" not in ln:
                    problems.append("%s.%s: line %d does not name the field" % (s, name, line))
                rows_out.append((s, pre + name, "%d:%d" % (off, sz), "", "%s:%d" % (refp, line), "libclang", note))
    seen = set()
    final = []
    for it, g, v, _k, ref, how, note in rows_out:
        key = "%s|%s|%s" % (it, g, v)
        if key in seen:
            problems.append("duplicate key " + key)
            continue
        seen.add(key)
        final.append((it, g, v, key, ref, how, note))
    with open(a.out, "w", encoding="utf-8", newline="\n") as f:
        f.write("item\tgroup\tvalue\tkey\tref\thow\tnotes\n")
        for r in final:
            f.write("\t".join(r) + "\n")
    print("rows=%d structs-checked=%d size-checks=%d field-line-checks=%d problems=%d"
          % (len(final), checks[0], checks[1], checks[2], len(problems)))
    for p in problems:
        print("PROBLEM: " + p, file=sys.stderr)
    sys.exit(1 if problems else 0)


main()
