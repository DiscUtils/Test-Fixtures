#!/usr/bin/env python3
"""Anchor list: on-disk layout of VDO (dm-vdo in Linux, and the vdo userspace tools) for the LVM catalog.

Run (Git Bash; libclang from the corpus venv, see tools/corpus/requirements.txt):

    ~/.venvs/corpus/Scripts/python.exe -I scripts/vdo_layout.py --src-root ~/.cache/corpus-src \
        --out vdo-layout.tsv [--at-tag linux=v5.2[,vdo=8.3.2.1]]

Arguments:
    --src-root  root of the source trees (default $CORPUS_SRC or ~/.cache/corpus-src); trees are read at
                <root>/<name>/<tag> (names: linux, vdo). Pinned tags: linux v7.3, vdo 8.3.2.1 (catalog/lvm/sources.json).
    --out       TSV: item group value key ref how notes   (key = item|group|value, unique)
    --at-tag    NAME=TAG[,NAME=TAG] run at another release. dm-vdo exists from linux v6.9 (REQUIRED_FROM); a tree
                without drivers/md/dm-vdo gives one "not present at <tag>" row. A tag that is not cached is an error.

Rows (item group value):
  * packed struct field      item=struct, group=field, value=OFFSET:SIZE in bytes (SIZE 0 = flexible array); how=libclang.
                             Bit fields: byte offset/size of the bytes they span, the bits in notes. `(sizeof)` row per struct.
                             Structs are those marked __packed in encodings.h, types.h, packer.h, indexer/*.h (on-disk ones).
  * encoded layout           item=<root encode function>[@variant], group=<chain:>expression, value=ABSOLUTE_OFFSET:SIZE;
                             how=libclang-ast: the AST of the encode_*/vdo_encode_* function bodies is walked in order with
                             a running offset (calls to other encode functions are inlined; loops and version tests are
                             evaluated from the tables LOOPS and SCENARIOS below). Offsets of the super block are absolute
                             in the super block, of the geometry block in the geometry block (block 0).
  * constants                item=enum or define name, group=const, value=number; header tables (id, version, size).
  * vdo:-prefixed rows       the vdo userspace tree, only where a struct field differs from Linux's.
`notes` says per row which method gave it.

Self-check (prints both counts, exits non-zero on mismatch): (1) per struct, the number of fields libclang found against a
plain text scan of the struct body; (2) encoded sizes against the source constants: geometry (header->size == offset + 4),
super block (VDO_ENCODED_HEADER_SIZE + VDO_COMPONENT_DATA_SIZE) and the packed-struct sizeofs against the *_ENCODED_SIZE
enum values; (3) the number of encode primitive calls reached by the walk against a token count over the same functions.
Exit non-zero (no TSV written) on any missing input, parse failure or mismatch.
"""
import argparse
import ctypes
import os
import re
import sys

PINNED = {"linux": "v7.3", "vdo": "8.3.2.1"}
REQUIRED_FROM = {"linux": "v6.9"}
VDO_DIR = "drivers/md/dm-vdo"

PRELUDE = r"""
typedef unsigned char u8, __u8;
typedef signed char s8;
typedef unsigned short u16, __le16;
typedef signed short s16;
typedef unsigned int u32, __le32;
typedef signed int s32;
typedef unsigned long long u64, __le64;
typedef signed long long s64;
typedef unsigned long long size_t;
typedef long long off_t;
typedef _Bool bool;
typedef struct { u8 b[16]; } uuid_t;
typedef struct { int counter; } atomic_t;
typedef struct { long long counter; } atomic64_t;
#define __packed __attribute__((packed))
#define __must_check
#define __always_unused
#define __printf(a, b)
#define __maybe_unused
#define __aligned(x) __attribute__((aligned(x)))
#define __cacheline_aligned
#define __user
#define __iomem
#define __rcu
#define bool _Bool
#define true 1
#define false 0
#define NULL ((void *)0)
#define SECTOR_SHIFT 9
#define UINT_MAX 0xffffffffU
#define U8_MAX 255
"""

# encode primitive -> bytes
ONDISK_ENUMS = {"vdo_state", "journal_operation", "partition_id", "vdo_metadata_type", "block_mapping_state",
                "volume_region_id", "block_map_page_validity", "region_kind", "region_type"}
PRIM = {"encode_u16_le": 2, "encode_u32_le": 4, "encode_u64_le": 8, "encode_s32_le": 4}

# (file, function, label, scenario): scenario values select version-dependent branches
ROOTS = [
    ("encodings.c", "vdo_encode_volume_geometry", "geometry_block@5", {"version": 5}),
    ("encodings.c", "vdo_encode_volume_geometry", "geometry_block@4", {"version": 4}),
    ("encodings.c", "vdo_encode_super_block", "super_block", {}),
    ("indexer/index-layout.c", "write_index_save_header", "uds_index_save_header", {}),
    ("indexer/index-layout.c", "write_layout_header", "uds_layout_header", {"converted": 1}),
    ("indexer/index-layout.c", "encode_region_table", "uds_region_table", {}),
    ("indexer/config.c", "uds_write_config_contents", "uds_config@8", {"version": 4}),
    ("indexer/config.c", "uds_write_config_contents", "uds_config@6", {"version": 3}),
    ("indexer/index-page-map.c", "uds_write_index_page_map", "uds_index_page_map", {}),
    ("indexer/delta-index.c", "uds_start_saving_delta_index", "uds_delta_index_header", {}),
]
# loop condition text -> iteration count (None = variable: one iteration shown, stride in notes)
LOOPS = {
    "id<VDO_VOLUME_REGION_COUNT": 2,
    "partition!=NULL": 4,
}
# functions whose body is variable-length: emitted as one `off:0` row, later offsets are relative to its end
OPAQUE = {"encode_region_table"}

STRUCT_FILES = ["constants.h", "types.h", "encodings.h", "packer.h", "indexer/config.h", "indexer/delta-index.h",
                "indexer/open-chapter.h"]
ENUM_FILES = ["constants.h", "types.h", "encodings.h", "packer.h", "indexer/index-layout.c", "indexer/config.c"]
DEFINE_FILES = {"encodings.h": r"^VDO_(SUPER_BLOCK|LAYOUT|RECOVERY_JOURNAL|SLAB_DEPOT|BLOCK_MAP|GEOMETRY_BLOCK)$",
                "indexer/index-layout.c": r"^(SUPER_VERSION_\w+|RL_SOLE_INSTANCE|MAGIC_SIZE)$"}


class Fail(Exception):
    pass


def strip_includes(text):
    return "\n".join("" if re.match(r"\s*#\s*include\b", l) else l for l in text.split("\n"))


NL = chr(10)


class TuText(str):
    pass


def build_tu_text(root, files, extra=""):
    parts = [PRELUDE]
    segs = []
    line = PRELUDE.count(NL) + 2
    for f in files:
        p = os.path.join(root, f)
        if not os.path.isfile(p):
            raise Fail("missing input " + p)
        with open(p, encoding="utf-8", errors="replace") as fh:
            t = strip_includes(fh.read())
        # clang ignores an attribute written after the closing brace of an enum (gcc applies it): move it in front
        # of the name; same number of lines, so the line map stays exact
        t = re.sub(r"\benum(\s+\w+)?(\s*)\{([^{}]*)\}\s*__packed\s*;",
                   lambda m: "enum __attribute__((packed))%s%s{%s};" % (m.group(1) or "", m.group(2), m.group(3)), t)
        n = t.count(NL) + 1
        segs.append((line, line + n - 1, f))
        parts.append(t)
        line += n
    parts.append(NL + extra)
    out = TuText(NL.join(parts))
    out.segs = segs
    return out


_N = [0]


def parse(ci, text, name=None):
    _N[0] += 1
    name = name or "tu%d.c" % _N[0]
    idx = ci.Index.create()
    REG[name] = text.segs
    tu = idx.parse(name, args=["-x", "c", "--target=x86_64-unknown-linux-gnu", "-std=gnu11", "-ferror-limit=0", "-w"], unsaved_files=[(name, text)],
                   options=ci.TranslationUnit.PARSE_DETAILED_PROCESSING_RECORD)
    for d in tu.diagnostics:
        if d.severity >= ci.Diagnostic.Fatal:
            raise Fail("fatal diagnostic: %s" % d.spelling)
    return tu


REG = {}


def loc(c):
    if not c.location.file:
        return (None, 0)
    segs = REG.get(c.location.file.name)
    ln = c.location.line
    if segs is None:
        return (c.location.file.name, ln)
    for a, b, f in segs:
        if a <= ln <= b:
            return (f, ln - a + 1)
    return ("__prelude__", ln)


def toks(c):
    return [t.spelling for t in c.get_tokens()]


def join(ts):
    """Tokens back to a compact expression: no space around . -> [ ] ( ), leading & dropped."""
    out = ""
    for t in ts:
        if out and (t[0].isalnum() or t[0] in "_\"") and (out[-1].isalnum() or out[-1] in "_\""):
            out += " "
        out += t
    return out


class Evaluator:
    def __init__(self, ci):
        self.ci = ci
        lib = ci.conf.lib
        lib.clang_Cursor_Evaluate.restype = ctypes.c_void_p
        lib.clang_Cursor_Evaluate.argtypes = [ci.Cursor]
        lib.clang_EvalResult_getAsLongLong.restype = ctypes.c_longlong
        lib.clang_EvalResult_getAsLongLong.argtypes = [ctypes.c_void_p]
        lib.clang_EvalResult_getKind.restype = ctypes.c_int
        lib.clang_EvalResult_getKind.argtypes = [ctypes.c_void_p]
        lib.clang_EvalResult_dispose.argtypes = [ctypes.c_void_p]
        self.lib = lib

    def value(self, c):
        r = self.lib.clang_Cursor_Evaluate(c)
        if not r:
            return None
        try:
            if self.lib.clang_EvalResult_getKind(r) != 1:  # CXEval_Int
                return None
            return self.lib.clang_EvalResult_getAsLongLong(r)
        finally:
            self.lib.clang_EvalResult_dispose(r)


# --------------------------------------------------------------------------------------------- structs
def own_file(c, files):
    f, _ = loc(c)
    return f in files


def collect_structs(ci, tu, files):
    """-> list of (name, cursor, record_cursor, line, file, kind) for packed records declared in `files`."""
    out, seen = [], set()
    kids = list(tu.cursor.get_children())
    for c in kids:
        rec, name = None, None
        if c.kind in (ci.CursorKind.STRUCT_DECL, ci.CursorKind.UNION_DECL) and c.is_definition() and c.spelling \
                and not c.spelling.startswith("(") and "anonymous" not in c.spelling:
            rec, name = c, c.spelling
        elif c.kind == ci.CursorKind.TYPEDEF_DECL:
            d = c.underlying_typedef_type.get_declaration()
            if d.kind in (ci.CursorKind.STRUCT_DECL, ci.CursorKind.UNION_DECL) and \
                    (not d.spelling or "anonymous" in d.spelling or d.spelling.startswith("(")):
                rec, name = d, c.spelling
        if rec is None or not own_file(c, files) or name in seen:
            continue
        if not any(k.kind == ci.CursorKind.PACKED_ATTR for k in rec.get_children()):
            continue
        seen.add(name)
        f, line = loc(c)
        out.append((name, c, rec, line, f, "union" if rec.kind == ci.CursorKind.UNION_DECL else "struct"))
    return out


def fref(tag, f, line, pfx=None):
    return "%s:%s/%s:%d" % (tag, VDO_DIR if pfx is None else pfx, f, line)


def struct_rows(ci, structs, prefix, ptag, pfx=None):
    rows, fieldcount = [], {}
    for name, c, rec, line, f, kind in structs:
        ty = rec.type
        size = ty.get_size()
        ref = fref(ptag, f, line, pfx)
        rows.append((prefix + name, "(sizeof)", str(size), ref, "libclang", "%s, __packed" % kind))
        n = 0
        for fd in rec.get_children():
            if fd.kind != ci.CursorKind.FIELD_DECL:
                continue
            n += 1
            _, fl = loc(fd)
            ref = fref(ptag, f, fl, pfx)
            fs = fd.type.get_size()
            if fs < 0:
                fs = 0
            note = "type " + fd.type.spelling
            if kind == "union":
                off = 0
            else:
                bo = ty.get_offset(fd.spelling)
                if bo < 0:
                    raise Fail("no offset for %s.%s" % (name, fd.spelling))
                off = bo // 8
            if fd.is_bitfield():
                w = fd.get_bitfield_width()
                bo = ty.get_offset(fd.spelling)
                off = bo // 8
                last = (bo + w - 1) // 8
                fs = last - off + 1
                note = "bit field: bits %d..%d of the struct, width %d (little-endian layout branch)" % (bo, bo + w - 1, w)
            rows.append((prefix + name, fd.spelling, "%d:%d" % (off, fs), ref, "libclang", note))
        fieldcount[name] = (n, ty)
    return rows, fieldcount


def text_field_count(text, name, kind):
    """Second count: plain text scan of the struct body (comments and #else branches removed)."""
    m = re.search(r"\b%s\s+%s\s*\{" % (kind, re.escape(name)), text)
    if not m:
        m = re.search(r"\}\s*__packed\s+%s\s*;" % re.escape(name), text)
        if not m:
            return None
        # typedef struct { ... } __packed name;  find the opening brace backwards
        depth, i = 0, m.start()
        while i >= 0:
            if text[i] == "}":
                depth += 1
            elif text[i] == "{":
                depth -= 1
                if depth == 0:
                    break
            i -= 1
        start = i + 1
    else:
        start = m.end()
    depth, i = 1, start
    while depth and i < len(text):
        depth += (text[i] == "{") - (text[i] == "}")
        i += 1
    body = text[start:i - 1]
    body = re.sub(r"/\*.*?\*/", "", body, flags=re.S)
    body = re.sub(r"//[^\n]*", "", body)
    # keep only the #if branch of  #if/#else/#endif
    body = re.sub(r"#\s*else.*?#\s*endif", "", body, flags=re.S)
    body = re.sub(r"#[^\n]*", "", body)
    # remove nested braces content (nested definitions are not used in these structs)
    return len([s for s in body.split(";") if s.strip()])


# --------------------------------------------------------------------------------------------- encode walker
class Walker:
    def __init__(self, ci, tu, ev, structs_by_name, ptag, rootfile):
        self.ci, self.tu, self.ev = ci, tu, ev
        self.funcs = {}
        for c in tu.cursor.get_children():
            if c.kind == ci.CursorKind.FUNCTION_DECL and c.is_definition():
                self.funcs[c.spelling] = c
        self.sb = structs_by_name
        self.ptag = ptag
        self.rows = []
        self.prim_calls = 0

    # ---- state: off (buffer offset), stream (stream offset base), pending rows (list of idx needing base)
    def run(self, fname, label, scen):
        self.label, self.scen = label, scen
        self.off = 0
        self.stream = 0
        self.pending = []
        self.rows = []
        self.rel_note = ""
        self.last_src = None
        self.chain = []
        self.prim_calls = 0
        self.walk(self.funcs[fname].get_children().__iter__().__next__() if False else self.body(fname))
        for i in self.pending:
            r = self.rows[i]
            o, s = r[2].split(":")
            self.rows[i] = r[:2] + ("%d:%s" % (int(o) + self.stream_base_for.get(i, 0), s),) + r[3:]
        return self.rows, self.off

    def body(self, fname):
        for k in self.funcs[fname].get_children():
            if k.kind == self.ci.CursorKind.COMPOUND_STMT:
                return k
        raise Fail("no body for " + fname)

    stream_base_for = {}

    def emit(self, group, size, c, how="libclang-ast", note=""):
        f, line = loc(c)
        group = group.lstrip("&")
        if group in ("0", "0U"):
            group = "(zero fill)"
        grp = (":".join(self.chain) + ":" if self.chain else "") + group
        if self.rel_note:
            note = (note + "; " if note else "") + self.rel_note
        self.rows.append((self.label, grp, "%d:%s" % (self.off, size), fref(self.ptag, f, line), how, note))
        self.pending.append(len(self.rows) - 1)
        self.stream_base_for = dict(self.stream_base_for)
        self.stream_base_for[len(self.rows) - 1] = 0
        if isinstance(size, int):
            self.off += size

    def is_skip(self, c):
        ts = toks(c)
        return bool(ts) and re.match(r"^(VDO_ASSERT\w*|BUILD_BUG_ON\w*|WARN\w*|vdo_log\w*)$", ts[0]) is not None

    def args(self, c):
        return [a for a in c.get_arguments()]

    def expand_struct(self, tyname, group, c, note):
        _, ty_ent = self.sb[tyname][0], self.sb[tyname]
        rec = ty_ent[2]
        for fd in rec.get_children():
            if fd.kind != self.ci.CursorKind.FIELD_DECL:
                continue
            ft = fd.type
            decl = ft.get_declaration()
            if decl.kind == self.ci.CursorKind.STRUCT_DECL and decl.spelling in self.sb:
                self.expand_struct(decl.spelling, group + "." + fd.spelling, c, note)
            else:
                self.emit(group + "." + fd.spelling, ft.get_size(), c, "libclang-ast", note)

    def walk(self, c):
        ci = self.ci
        K = ci.CursorKind
        if self.is_skip(c):
            return
        k = c.kind
        if k == K.COMPOUND_STMT:
            for ch in c.get_children():
                self.walk(ch)
        elif k == K.IF_STMT:
            self.do_if(c)
        elif k == K.FOR_STMT:
            self.do_for(c)
        elif k == K.CALL_EXPR:
            self.do_call(c)
        elif k in (K.BINARY_OPERATOR, K.COMPOUND_ASSIGNMENT_OPERATOR):
            self.do_binop(c)
        else:
            for ch in c.get_children():
                self.walk(ch)

    def do_call(self, c):
        name = c.spelling
        a = self.args(c)
        if name in PRIM:
            self.prim_calls += 1
            self.emit(join(toks(a[2])) if len(a) > 2 else "?", PRIM[name], c, note="encode call %s" % name)
        elif name == "encode_version_number" or name == "vdo_encode_header":
            self.prim_calls += 1
            tn = "packed_version_number" if name == "encode_version_number" else "packed_header"
            g = join(toks(a[2])) if len(a) > 2 else "?"
            self.expand_struct(tn, g, c, "encode call %s (packed %s)" % (name, tn))
        elif name == "memcpy":
            if len(a) >= 2:
                t = toks(a[1])
                self.last_src = re.sub(r"^\(.*?\*\)", "", join([x for x in t if x != "&"]))
        elif name == "uds_write_to_buffered_writer":
            size_c = a[2]
            n = self.ev.value(size_c)
            src = join(toks(a[1]))
            lexpr = join(toks(size_c))
            if src == "buffer" or lexpr == "offset":
                self.flush_buffer()  # the local buffer is written at the current stream position
            else:
                base_off = self.off
                self.off = self.stream
                self.emit(src, n if n is not None else 0, c,
                          note="stream write (file offset) of %s%s" % (lexpr, "" if n is not None else " (variable length)"))
                self.stream += n or 0
                self.off = base_off
        elif name in OPAQUE:
            self.emit("<%s: variable size>" % name, 0, c,
                      note="region table: 24-byte header + payload + count*24-byte regions; later offsets relative to its end")
            self.rel_note = "offset relative to the end of the region table"
            self.off = 0
        elif name in self.funcs and re.search(r"encode_", name):
            self.chain.append(name)
            self.walk(self.body(name))
            self.chain.pop()

    def flush_buffer(self):
        # rows emitted from the local buffer get the stream offset of the buffer start added
        base = self.stream
        for i, r in enumerate(self.rows):
            if "stream write" in r[5]:
                continue
            if i in self.flushed:
                continue
            o, s = r[2].split(":")
            self.rows[i] = r[:2] + ("%d:%s" % (int(o) + base, s),) + r[3:5] + (
                (r[5] + "; " if r[5] else "") + "offset in the file = stream position of the buffer (%d) + buffer offset" % base,)
            self.flushed.add(i)
        self.stream += self.off

    flushed = set()

    def do_binop(self, c):
        ch = list(c.get_children())
        ts = toks(c)
        # offset += X
        if "+=" in ts and ts[:2] in (["offset", "+="], ["*", "offset"]) or (len(ts) > 1 and "offset" in ts[:3] and "+=" in ts[:4]):
            rhs = ch[-1]
            n = self.ev.value(rhs)
            if n is None:
                raise Fail("cannot evaluate += at %s:%d: %s" % (loc(c) + ()) if False else
                           "cannot evaluate '+=' at %s:%d: %s" % (loc(c)[0], loc(c)[1], join(ts)))
            ty = None
            for d in rhs.walk_preorder():
                if d.kind == self.ci.CursorKind.DECL_REF_EXPR:
                    t = d.type.get_declaration()
                    if t.spelling in self.sb:
                        ty = t.spelling
                    break
            grp = self.last_src or join(ts[ts.index("+=") + 1:])
            if ty:
                self.expand_struct(ty, grp, c, "memcpy of packed struct %s" % ty)
            else:
                self.emit(grp, n, c, note="memcpy + offset += %s" % join(ts[ts.index("+=") + 1:]))
            self.last_src = None
            return
        # buffer[offset++] = X
        if ts and ts[0] == "buffer" and "++" in ts[:8] and "=" in ts:
            rhs = join(ts[ts.index("=") + 1:])
            self.emit(rhs, 1, c, note="single byte store buffer[offset++]")
            return
        for x in ch:
            self.walk(x)

    def dry(self, c):
        save = (self.off, self.stream, list(self.rows), list(self.pending), self.rel_note, self.last_src,
                set(self.flushed), self.prim_calls)
        n0 = len(self.rows)
        self.walk(c)
        got = self.rows[n0:]
        size = sum(int(r[2].split(":")[1]) for r in got if r[2].split(":")[1].isdigit())
        (self.off, self.stream, self.rows, self.pending, self.rel_note, self.last_src, self.flushed,
         self.prim_calls) = save
        return got, size

    def cond_text(self, cond):
        return join(toks(cond))

    def do_if(self, c):
        ch = list(c.get_children())
        cond, then = ch[0], ch[1]
        els = ch[2] if len(ch) > 2 else None
        ct = self.cond_text(cond)
        if self.is_skip(cond) or "VDO_ASSERT" in ct:
            return
        m = re.fullmatch(r"version(>=|>)(\d+)", ct)
        if m and "version" in self.scen:
            v = self.scen["version"]
            ok = v >= int(m.group(2)) if m.group(1) == ">=" else v > int(m.group(2))
            br = then if ok else els
            if br is not None:
                self.walk(br)
            return
        if ct.startswith("is_converted_super_block") and "converted" in self.scen:
            self.walk(then)
            return
        if ct.startswith("result"):
            return  # error-return paths: not layout
        # unknown condition
        if els is not None:
            tr, ts_ = self.dry(then)
            er, es = self.dry(els)
            if len(tr) == 1 and len(er) == 1 and ts_ == es:
                # same size either way: one row, both expressions named
                n0 = len(self.rows)
                self.walk(then)
                r = self.rows[n0]
                self.rows[n0] = r[:1] + (ct,) + r[2:5] + (
                    (r[5] + "; " if r[5] else "") + "value written: %s if true, else %s" % (tr[0][1], er[0][1]),)
                return
        n0 = len(self.rows)
        self.walk(then)
        for i in range(n0, len(self.rows)):
            r = self.rows[i]
            self.rows[i] = r[:5] + ((r[5] + "; " if r[5] else "") + "conditional on: %s" % ct,)

    @staticmethod
    def idx_group(g, i):
        if ":" in g:
            a, b = g.rsplit(":", 1)
            return "%s:[%d].%s" % (a, i, b)
        return "[%d].%s" % (i, g)

    def do_for(self, c):
        ch = list(c.get_children())
        body = ch[-1]
        ts = toks(c)
        # condition text: between the first and second ';' at depth 1
        semi = [i for i, t in enumerate(ts) if t == ";"]
        cond = join(ts[semi[0] + 1:semi[1]]) if len(semi) >= 2 else ""
        n = LOOPS.get(cond, None)
        if n is None and cond not in LOOPS:
            n = 1
            note = "loop (%s) with variable count: one iteration shown" % cond
        else:
            note = "loop (%s) x%d" % (cond, n)
        for i in range(n):
            n0 = len(self.rows)
            self.walk(body)
            for j in range(n0, len(self.rows)):
                r = self.rows[j]
                self.rows[j] = r[:1] + (self.idx_group(r[1], i),) + r[2:5] + ((r[5] + "; " if r[5] else "") + note,)


def count_prims_text(ci, tu, fnames):
    """Second count: tokens over the same functions (one count per call-site, loops/ifs counted once)."""
    n = 0
    for c in tu.cursor.get_children():
        if c.kind == ci.CursorKind.FUNCTION_DECL and c.is_definition() and c.spelling in fnames:
            ts = toks(c)
            for i, t in enumerate(ts[:-1]):
                if t in PRIM and ts[i + 1] == "(":
                    n += 1
                if t in ("encode_version_number", "vdo_encode_header") and ts[i + 1] == "(" and \
                        not (i > 0 and ts[i - 1] in ("void", "int")):
                    n += 1
    return n


# --------------------------------------------------------------------------------------------- constants
def const_rows(ci, tu, ev, ptag, files):
    rows = []
    for c in tu.cursor.get_children():
        if not own_file(c, files):
            continue
        f, line = loc(c)
        if c.kind == ci.CursorKind.ENUM_DECL:
            en = c.spelling if c.spelling and "anonymous" not in c.spelling and "unnamed" not in c.spelling                 and not c.spelling.startswith("(") else "(anon enum)"
            if en != "(anon enum)" and en not in ONDISK_ENUMS:
                continue  # in-memory only (completion types, priorities, ...)
            for k in c.get_children():
                if k.kind == ci.CursorKind.ENUM_CONSTANT_DECL:
                    ex = join(toks(k)[2:]) if len(toks(k)) > 2 else ""
                    rows.append((k.spelling, "const", str(k.enum_value), fref(ptag, f, loc(k)[1]),
                                 "libclang", "enum %s%s" % (en, "; defined as: " + ex if ex and not re.fullmatch(r"-?\d+", ex) else "")))
        elif c.kind == ci.CursorKind.MACRO_DEFINITION and f in DEFINE_FILES and re.match(DEFINE_FILES[f], c.spelling):
            ts = toks(c)[1:]
            v = join(ts)
            rows.append((c.spelling, "const", v if re.fullmatch(r"\d+", v) else v, fref(ptag, f, line),
                         "define", "#define"))
    return rows


def header_table_rows(ci, tu, ev, ptag, files, size_vals):
    """`const struct header NAME = {...}` / `struct version_number NAME = {...}` initialisers (token pass of the VAR_DECL)."""
    rows, exprs = [], {}
    for c in tu.cursor.get_children():
        if c.kind != ci.CursorKind.VAR_DECL or not own_file(c, files) or not c.is_definition():
            continue
        tn = c.type.spelling
        if "struct header" not in tn and "struct version_number" not in tn:
            continue
        f, line = loc(c)
        ts = toks(c)
        txt = join(ts)
        ref = fref(ptag, f, line)
        for fld, pat in (("id", r"\.id=(\w+)"), ("major", r"\.major_version=(\d+)"), ("minor", r"\.minor_version=(\d+)")):
            m = re.search(pat, txt)
            if m:
                rows.append((c.spelling, fld, m.group(1), ref, "table", "token pass of the initialiser"))
        if "." in ts and "size" in ts:
            for i in range(len(ts) - 2):
                if ts[i] == "." and ts[i + 1] == "size" and ts[i + 2] == "=":
                    depth, j, e = 0, i + 3, []
                    while j < len(ts):
                        t = ts[j]
                        if t in "({":
                            depth += 1
                        elif t in ")}":
                            if depth == 0:
                                break
                            depth -= 1
                        elif t == "," and depth == 0:
                            break
                        e.append(t)
                        j += 1
                    exprs[c.spelling] = (" ".join(e), ref)
    return rows, exprs


# --------------------------------------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src-root", default=os.environ.get("CORPUS_SRC") or os.path.expanduser("~/.cache/corpus-src"))
    ap.add_argument("--out", required=True)
    ap.add_argument("--at-tag", default="")
    a = ap.parse_args()
    tags = dict(PINNED)
    for part in [p for p in a.at_tag.split(",") if p]:
        if "=" in part:
            n, t = part.split("=", 1)
        else:
            n, t = "linux", part
        if n not in tags:
            raise Fail("unknown source name " + n)
        tags[n] = t
    import clang.cindex as ci
    lroot = os.path.join(a.src_root, "linux", tags["linux"])
    vroot = os.path.join(a.src_root, "vdo", tags["vdo"])
    for r in (lroot, vroot):
        if not os.path.isdir(r):
            raise Fail("tree not cached: " + r)
    ltag = "linux:" if tags["linux"] == PINNED["linux"] else "linux@%s:" % tags["linux"]
    ltag_ref = "linux" if tags["linux"] == PINNED["linux"] else "linux@" + tags["linux"]
    vtag_ref = "vdo" if tags["vdo"] == PINNED["vdo"] else "vdo@" + tags["vdo"]
    rows = []
    droot = os.path.join(lroot, VDO_DIR)
    if not os.path.isdir(droot):
        rows.append(("dm-vdo", "(not present)", "", "%s:%s" % (ltag_ref, VDO_DIR), "table",
                     "not present at %s (dm-vdo is required from %s)" % (tags["linux"], REQUIRED_FROM["linux"])))
        write(a.out, rows)
        print("vdo_layout: dm-vdo not present at %s: 1 row" % tags["linux"])
        return 0
    ev = Evaluator(ci)
    checks = []

    # ---- 1. packed structs and constants (one TU of the headers)
    texts = {}
    for f in set(STRUCT_FILES + ENUM_FILES + ["encodings.c"]):
        with open(os.path.join(droot, f), encoding="utf-8", errors="replace") as fh:
            texts[f] = fh.read()
    hfiles = ["constants.h", "types.h", "encodings.h", "packer.h", "indexer/config.h", "indexer/delta-index.h",
              "indexer/open-chapter.h", "encodings.c"]
    extra_files = ["indexer/index-layout.c"]
    # first pass collects header-table size expressions, second pass evaluates them as enum constants
    tu_text = build_tu_text(droot, hfiles + extra_files)
    tu = parse(ci, tu_text)
    set_files = set(hfiles + extra_files)
    structs = collect_structs(ci, tu, set(STRUCT_FILES) | {"encodings.c"})
    sb = {s[0]: s for s in structs}
    srows, fcount = struct_rows(ci, structs, "", ltag_ref)
    rows += srows
    # self-check 1: field counts
    bad = []
    for name, c, rec, line, f, kind in structs:
        t = text_field_count(texts[f], name, kind)
        n = fcount[name][0]
        if t is None or t != n:
            bad.append("%s: libclang %s vs text %s" % (name, n, t))
    checks.append(("struct field counts", sum(v[0] for v in fcount.values()),
                   sum(text_field_count(texts[s[4]], s[0], s[5]) or 0 for s in structs), bad))
    # constants and header tables
    ctab = const_rows(ci, tu, ev, ltag_ref, set(ENUM_FILES) | set(DEFINE_FILES))
    htab, exprs = header_table_rows(ci, tu, ev, ltag_ref, {"encodings.c"}, {})
    extra = "\n".join("enum { __sz_%s = (%s) };" % (n, e) for n, (e, r) in exprs.items())
    tu2 = parse(ci, build_tu_text(droot, hfiles + extra_files, extra))
    szv = {}
    for c in tu2.cursor.get_children():
        if c.kind == ci.CursorKind.ENUM_DECL:
            for k in c.get_children():
                if k.spelling.startswith("__sz_"):
                    szv[k.spelling[5:]] = k.enum_value
    for n, (e, ref) in exprs.items():
        if n not in szv:
            raise Fail("cannot evaluate size of header table " + n)
        htab.append((n, "size", str(szv[n]), ref, "table", "token pass; expression: %s" % e))
    rows += ctab + htab
    cv = {r[0]: int(r[2]) for r in ctab if re.fullmatch(r"-?\d+", r[2])}

    # ---- 2. encode walks
    totals = {}
    walked_prims = 0
    all_text_prims = 0
    tus = {}
    for (f, fn, label, scen) in ROOTS:
        if f not in tus:
            deps = ["constants.h", "types.h", "encodings.h"] if f == "encodings.c" else ["constants.h", "types.h", "encodings.h"]
            if f == "encodings.c":
                deps = ["constants.h", "types.h", "encodings.h"]
            tus[f] = parse(ci, build_tu_text(droot, deps + ["indexer/config.h", "indexer/delta-index.h"] + [f]
                                              if f != "encodings.c" else deps + [f]))
        w = Walker(ci, tus[f], ev, sb, ltag_ref, f)
        w.flushed = set()
        w.stream_base_for = {}
        if fn not in w.funcs:
            raise Fail("root function %s not found in %s" % (fn, f))
        rr, end = w.run(fn, label, scen)
        rows += rr
        totals[label] = end
        walked_prims += w.prim_calls
        rows.append((label, "(end of encoded data, before the checksum if any)" if False else "(encoded bytes)", "0:%d" % end,
                     "%s:%s/%s:%d" % (ltag_ref, VDO_DIR, f, loc(w.funcs[fn])[1]), "libclang-ast",
                     "running offset when the function returns"))
    # magics, version strings and version tables of every file walked, plus packer.c (compressed block version)
    tus["packer.c"] = parse(ci, build_tu_text(droot, ["constants.h", "types.h", "encodings.h", "packer.h", "packer.c"]))
    for f, t in tus.items():
        for c in t.cursor.get_children():
            if c.kind != ci.CursorKind.VAR_DECL or not own_file(c, {f}) or not c.is_definition():
                continue
            ts = toks(c)
            fl, line = loc(c)
            ref = "%s:%s/%s:%d" % (ltag_ref, VDO_DIR, fl, line)
            strs = [x for x in ts if x.startswith('"')]
            txt = join(ts)
            if strs and re.search(r"MAGIC|VERSION", c.spelling) and "[" in txt:
                rows.append((c.spelling, "const", strs[0], ref, "table", "string initialiser"))
            elif c.spelling == "REGION_MAGIC":
                rows.append((c.spelling, "const", ts[-1], ref, "table", "u64 initialiser ('AlbRgn01')"))
            elif "struct version_number" in c.type.spelling and f != "encodings.c":
                for fld, pat in (("major", r"\.major_version=(\d+)"), ("minor", r"\.minor_version=(\d+)")):
                    m = re.search(pat, txt)
                    if m:
                        rows.append((c.spelling, fld, m.group(1), ref, "table", "token pass of the initialiser"))
            elif "struct index_state_version" in c.type.spelling:
                for fld, pat in (("signature", r"\.signature=(-?\d+)"), ("version_id", r"\.version_id=(-?\d+)")):
                    m = re.search(pat, txt)
                    if m:
                        rows.append((c.spelling, fld, m.group(1), ref, "table", "token pass of the initialiser"))
    # self-check 2: sizes against source constants
    bad = []
    enc_hdr = cv.get("VDO_ENCODED_HEADER_SIZE")
    comp = cv.get("VDO_COMPONENT_DATA_SIZE")
    if enc_hdr is None or comp is None:
        bad.append("VDO_ENCODED_HEADER_SIZE / VDO_COMPONENT_DATA_SIZE missing from the enum constants")
    else:
        # super block: header + component data + 4-byte checksum
        if totals["super_block"] != enc_hdr + comp + 4:
            bad.append("super_block walked %d != %d + %d + 4" % (totals["super_block"], enc_hdr, comp))
        # geometry: GEOMETRY_BLOCK_HEADER_x.size == offset + 4 at the assert
        for lab, hn in (("geometry_block@5", "GEOMETRY_BLOCK_HEADER_5_0"), ("geometry_block@4", "GEOMETRY_BLOCK_HEADER_4_0")):
            hs = [int(r[2]) for r in htab if r[0] == hn and r[1] == "size"]
            # the walk ends after the checksum? the checksum is encoded with encode_u32_le: total = size
            if not hs or totals[lab] != hs[0]:
                bad.append("%s walked %d != header size %s" % (lab, totals[lab], hs))
        sz = {s[0]: fcount[s[0]][1].get_size() for s in structs}
        for cn, calc in (("BLOCK_MAP_COMPONENT_ENCODED_SIZE", enc_hdr + sz["block_map_state_2_0"]),
                         ("RECOVERY_JOURNAL_COMPONENT_ENCODED_SIZE", enc_hdr + sz["recovery_journal_state_7_0"]),
                         ("SLAB_DEPOT_COMPONENT_ENCODED_SIZE", enc_hdr + sz["slab_depot_state_2_0"]),
                         ("VDO_LAYOUT_ENCODED_SIZE", enc_hdr + sz["layout_3_0"] + 4 * sz["partition_3_0"])):
            if cv.get(cn) != calc:
                bad.append("%s: enum %s vs sizeof sum %s" % (cn, cv.get(cn), calc))
        # compressed block header per COMPRESSED_BLOCK_1_0_SIZE = 4+4+2*14
        if sz.get("compressed_block_header") != 4 + 4 + 2 * 14:
            bad.append("compressed_block_header size %s != 36" % sz.get("compressed_block_header"))
    checks.append(("encoded sizes vs source constants", len(totals), len(totals), bad))
    # self-check 3: primitive call counts (static sites reached once) -- AST walk counts loop bodies per iteration, so
    # compare with the token count over the same functions only for the functions walked exactly once
    once = [("indexer/index-layout.c", "write_index_save_header", "uds_index_save_header"),
            ("indexer/index-layout.c", "encode_region_table", "uds_region_table"),
            ("indexer/index-page-map.c", "uds_write_index_page_map", "uds_index_page_map"),
            ("indexer/delta-index.c", "uds_start_saving_delta_index", "uds_delta_index_header")]
    bad = []
    tot_a = tot_b = 0
    for f, fn, label in once:
        w = Walker(ci, tus[f], ev, sb, ltag_ref, f)
        w.flushed = set()
        w.stream_base_for = {}
        w.run(fn, label, {})
        b = count_prims_text(ci, tus[f], {fn})
        tot_a += w.prim_calls
        tot_b += b
        if fn == "encode_region_table":
            continue  # a loop body: counted once by tokens, once by the walk (variable loop = 1 iteration)
        if w.prim_calls != b:
            bad.append("%s: walk %d vs tokens %d" % (fn, w.prim_calls, b))
    checks.append(("encode primitive calls", tot_a, tot_b, bad))

    # ---- 3. vdo userspace: only where a struct field differs
    uroot = os.path.join(vroot, "utils", "vdo")
    ufiles = ["constants.h", "types.h", "encodings.h"]
    for f in ufiles:
        if not os.path.isfile(os.path.join(uroot, f)):
            raise Fail("missing vdo userspace file " + f)
    utu = parse(ci, build_tu_text(uroot, ufiles), None)
    ustructs = collect_structs(ci, utu, set(ufiles))
    urows, _ = struct_rows(ci, ustructs, "vdo:", vtag_ref, "utils/vdo")
    known = {(r[0], r[1], r[2]) for r in srows}
    ndiff = 0
    for r in urows:
        base = r[0][4:]
        if (base, r[1], r[2]) not in known:
            ndiff += 1
            r = (r[0], r[1], r[2], r[3], r[4],
                 (r[5] + "; " if r[5] else "") + "differs from (or absent in) Linux dm-vdo")
            rows.append(r)
    rows.append(("vdo:(userspace structs compared)", "count", str(len(ustructs)), "%s:utils/vdo/encodings.h:1" % vtag_ref,
                 "libclang", "%d struct rows differ from Linux's; userspace encode functions not walked" % ndiff))

    # ---- finish
    ok = True
    for name, x, y, bad in checks:
        print("self-check %s: %s vs %s%s" % (name, x, y, "" if not bad and x == y else "  MISMATCH " + "; ".join(bad)))
        if bad or x != y:
            ok = False
    if not ok:
        write(a.out + ".failed", rows)
        print("vdo_layout: self-check failed, no TSV written", file=sys.stderr)
        return 2
    write(a.out, rows)
    from collections import Counter
    cnt = Counter(r[0] for r in rows)
    print("vdo_layout: %d rows, %d items" % (len(rows), len(cnt)))
    return 0


def write(out, rows):
    seen, lines = set(), ["item\tgroup\tvalue\tkey\tref\thow\tnotes"]
    for r in rows:
        item, grp, val, ref, how, notes = r
        key = "%s|%s|%s" % (item, grp, val)
        if key in seen:
            # identical rows (same item, group, value) are one fact
            continue
        seen.add(key)
        lines.append("\t".join([item, grp, val, key, ref, how, notes.replace("\t", " ").replace("\n", " ")]))
    with open(out, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Fail as e:
        print("vdo_layout: FAILED: %s" % e, file=sys.stderr)
        sys.exit(1)
