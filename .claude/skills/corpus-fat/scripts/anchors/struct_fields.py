#!/usr/bin/env python3
"""Anchor list: the fields of every on-disk struct the FAT sources define.

Trees: linux (msdos_fs.h), dosfstools (src/), mtools (msdos.h), FreeDOS kernel (hdr/) and FreeDOS format (btstrct.h).
Groups: the struct name; prefixed dosfstools: / mtools: / freedos-kernel: / freedos-format: for the other trees.

Run (needs the venv with libclang: ~/.venvs/corpus/Scripts/python on Windows, bin/python elsewhere):

    python -I struct_fields.py --src-root ~/.cache/corpus-src --out .corpus-work/fat/lists/on-disk/struct-fields.tsv \
        [--at-tag linux=v3.16,dosfstools=v2.11 | --at-tag v3.16] [--self-check-file self-check.txt]

Arguments:
    --src-root   root of the source trees, read at <root>/<name>/<tag> (default $CORPUS_SRC or ~/.cache/corpus-src);
                 when that directory lacks the file, `git show <tag>:<path>` from a git checkout under <root>/<name>/.
    --out        TSV: item group value key ref how notes (key = item|group|value, unique).
                 Field rows: item = STRUCT.path.to.field, value = OFFSET:SIZE in bytes relative to the start of the
                 outermost struct (arrays: whole size, element count in notes; nested struct/union members: one row for
                 the member and one per leaf below it). A row `struct NAME` / `union NAME` has the sizeof as value.
    --at-tag     NAME=TAG[,NAME=TAG] (NAME linux, dosfstools, mtools, kernel, format) or a bare TAG (applies to each
                 source that has that tag); refs then carry @TAG. An input declared in SPECS (from_tag) and absent
                 before its tag gives one "not present at TAG" row; from its tag on, a missing input fails.
    --self-check-file  where the self-check and the cross-tree comparison are written (default: self-check.txt next to --out).

How: each file is read as text (comments blanked, #include lines blanked, line numbers kept), parsed by libclang in a child
process (60 s limit) with a stub prelude of fixed-width typedefs passed as -include; the structs are walked for offsets and
sizes (how = libclang). A second, independent text pass lays each struct out by hand (packed, sizes of the base types from a
table) and must agree on every leaf field; the linux structs are also checked against their known totals. Then the boot sector,
directory entry, LFN and FSInfo fields of the trees are compared by field meaning against the linux offsets; disagreements are
written to the self-check file as findings (not failures).
Exit non-zero (no TSV) on a missing input, a missing struct, a parse error in a target, a timeout, or a self-check mismatch.
"""
import argparse, json, os, re, subprocess, sys

PER_FILE_LIMIT = 60

PRE_STD = r"""
typedef unsigned char u8, __u8, uint8_t, u_int8_t;
typedef signed char s8, __s8, int8_t;
typedef unsigned short u16, __u16, __le16, __be16, uint16_t;
typedef signed short s16, __s16, int16_t;
typedef unsigned int u32, __u32, __le32, __be32, uint32_t;
typedef signed int s32, __s32, int32_t;
typedef unsigned long long u64, __u64, __le64, uint64_t;
typedef long off_t, __kernel_off_t, ssize_t;
typedef unsigned long size_t;
"""
# FreeDOS: 16-bit DOS C. Fixed-width stand-ins: UBYTE 1, UWORD 2, ULONG 4; structs packed (algnbyte.h = pack(1)).
PRE_DOS = r"""
#pragma pack(1)
typedef char BYTE; typedef short WORD; typedef int DWORD; typedef int LONG;
typedef unsigned char UBYTE; typedef unsigned short UWORD; typedef unsigned int UDWORD; typedef unsigned int ULONG;
typedef unsigned short UNICODE; typedef unsigned short dtime; typedef unsigned short ddate; typedef short SHORT;
typedef unsigned short CLUSTER;
#define FAR
"""
PRE_FMT = "#pragma pack(1)\n"
PRE_MT = "#define NONULLTERM\n"

DEFAULT_TAGS = {"linux": "v7.3", "dosfstools": "v4.2", "mtools": "4.0.50", "kernel": "ke2046", "format": "v0.92a"}

# targets per file; from_tag: the release from which the file is required (before it: one "not present" row)
SPECS = [
    dict(src="linux", paths=["include/uapi/linux/msdos_fs.h", "include/linux/msdos_fs.h"], prefix="", pre=PRE_STD, from_tag="v2.6.28", natural=True,
         targets=[("struct", "fat_boot_sector"), ("struct", "fat_boot_fsinfo"), ("struct", "msdos_dir_entry"), ("struct", "msdos_dir_slot")],
         assume="x86_64, __u8/__le16/__le32 fixed width"),
    dict(src="dosfstools", paths=["src/fsck.fat.h"], prefix="dosfstools:", pre=PRE_STD, from_tag="v3.0.0",
         defs=[("src/msdos_fs.h", "MSDOS_NAME")],
         targets=[("struct", "boot_sector"), ("struct", "boot_sector_16"), ("struct", "info_sector"), ("typedef", "DIR_ENT")],
         assume="x86_64, uintN_t fixed width, packed as declared (info_sector is unpacked but naturally aligned)"),
    dict(src="dosfstools", paths=["src/mkfs.fat.c"], prefix="dosfstools:", pre=PRE_STD, from_tag="v3.0.0",
         targets=[("struct", "msdos_volume_info"), ("struct", "msdos_boot_sector"), ("struct", "fat32_fsinfo")],
         assume="x86_64, uintN_t fixed width, packed as declared"),
    dict(src="dosfstools", paths=["src/msdos_fs.h"], prefix="dosfstools:", pre=PRE_STD, from_tag="v3.0.0",
         targets=[("struct", "msdos_dir_entry")], assume="x86_64, uintN_t fixed width, packed as declared"),
    dict(src="mtools", paths=["msdos.h"], prefix="mtools:", pre=PRE_STD + PRE_MT, from_tag="4.0.50",
         targets=[("struct", "directory"), ("typedef", "InfoSector_t"), ("typedef", "label_blk_t"), ("struct", "fat32_t"),
                  ("typedef", "oldboot_t"), ("struct", "bootsector_s"), ("union", "bootsector")],
         assume="x86_64, all members unsigned char/char arrays (no padding possible)"),
    dict(src="kernel", paths=["hdr/fat.h"], prefix="freedos-kernel:", pre=PRE_STD + PRE_DOS, from_tag="ke2046", pack1=True,
         targets=[("struct", "dirent"), ("struct", "lfn_entry")],
         assume="16-bit DOS C: UBYTE=1 UWORD/UNICODE/dtime/ddate=2 ULONG=4 assumed, pack(1) assumed (algnbyte.h)"),
    dict(src="kernel", paths=["hdr/device.h"], prefix="freedos-kernel:", pre=PRE_STD + PRE_DOS, from_tag="ke2046", pack1=True,
         cdefs=["WITHFAT32"], targets=[("typedef", "bpb"), ("typedef", "boot"), ("struct", "fsinfo")],
         assume="16-bit DOS C: UBYTE=1 UWORD=2 ULONG/UDWORD/DWORD/LONG=4 assumed, pack(1) assumed, WITHFAT32 defined"),
    dict(src="format", paths=["btstrct.h"], prefix="freedos-format:", pre=PRE_FMT, from_tag="v0.92a", pack1=True,
         subst=[("#define BT16 unsigned int", "#define BT16 unsigned short")],
         targets=[("typedef", "STD_BS"), ("typedef", "STD_BPB"), ("typedef", "FAT32_BPB"), ("typedef", "EXT_BS")],
         assume="16-bit DOS C: BT16 (unsigned int) read as 2 bytes (rewritten to unsigned short), BT8 = 1, pack(1)"),
]


class Fail(Exception): pass
class Missing(Fail): pass


def tag_key(tag):
    return tuple(int(x) for x in re.findall(r"\d+", tag))


def find_checkout(root, name, tag):
    base = os.path.join(root, name)
    cands = [os.path.join(base, tag)] + ([os.path.join(base, d) for d in sorted(os.listdir(base))] if os.path.isdir(base) else [])
    for g in cands:
        if os.path.exists(os.path.join(g, ".git")) and subprocess.run(
                ["git", "-C", g, "rev-parse", "-q", "--verify", tag + "^{commit}"], capture_output=True).returncode == 0:
            return g
    return None


class Sources:
    def __init__(self, root, tags):
        self.root, self.tags, self.log = root, tags, []

    def read(self, name, path):
        tag = self.tags[name]
        full = os.path.join(self.root, name, tag, path)
        if os.path.isfile(full):
            data = open(full, "rb").read()
        else:
            tree = os.path.join(self.root, name, tag)
            co = find_checkout(self.root, name, tag)
            if co is None:
                if os.path.isdir(tree) and not os.path.exists(os.path.join(tree, ".git")):
                    raise Missing("%s:%s missing at %s" % (name, path, tag))
                raise Fail("no checkout of %s has tag %s" % (name, tag))
            r = subprocess.run(["git", "-C", co, "show", "%s:%s" % (tag, path)], capture_output=True)
            if r.returncode != 0:
                err = r.stderr.decode("utf-8", "replace")
                raise (Missing if ("does not exist" in err or "exists on disk, but not in" in err) else Fail)(
                    "git show %s:%s: %s" % (tag, path, err.strip()))
            data = r.stdout
        self.log.append("%s:%s@%s" % (name, path, tag))
        return data.decode("utf-8", "replace").replace("\r\n", "\n")


def blank_comments(t):
    """Comments -> spaces (newlines kept), so line numbers survive; string/char literals respected."""
    out, i, n = [], 0, len(t)
    while i < n:
        c = t[i]
        if t.startswith("/*", i):
            j = t.find("*/", i + 2); j = n if j < 0 else j + 2
            out.append("".join(ch if ch == "\n" else " " for ch in t[i:j])); i = j
        elif t.startswith("//", i):
            j = t.find("\n", i); j = n if j < 0 else j
            out.append(" " * (j - i)); i = j
        elif c in "\"'":
            j = i + 1
            while j < n and t[j] != c and t[j] != "\n":
                j += 2 if t[j] == "\\" else 1
            out.append(t[i:j + 1]); i = j + 1
        else:
            out.append(c); i += 1
    return "".join(out)


def prepare(text, spec):
    for old, new in spec.get("subst", []):
        if old not in text:
            raise Fail("substitution text not found: %r" % old)
        text = text.replace(old, new)
    return re.sub(r"(?m)^[ \t]*#[ \t]*include\b.*$", "", blank_comments(text))


def define_value(text, name):
    m = re.search(r"(?m)^[ \t]*#[ \t]*define[ \t]+%s[ \t]+([^\n]+)" % re.escape(name), blank_comments(text))
    if not m:
        raise Fail("#define %s not found" % name)
    return m.group(1).strip()


# ------------------------------------------------------------------------------------------------ libclang worker
def worker_main():
    import clang.cindex as ci
    req = json.load(sys.stdin)
    index = ci.Index.create()
    pre_name, main_name = "/virtual/prelude.h", "/virtual/main.c"
    args = ["-x", "c", "-nostdinc", "-ffreestanding", "-fsyntax-only", "-ferror-limit=0", "-Wno-everything",
            "-target", "x86_64-unknown-linux-gnu"] + ["-D" + d for d in req["cdefs"]] + (["-fpack-struct=1"] if req["pack1"] else [])
    full = req["prelude"] + chr(10) + req["text"]
    LOFF = req["prelude"].count(chr(10)) + 1
    tu = index.parse(main_name, args=args, unsaved_files=[(main_name, full)],
                     options=ci.TranslationUnit.PARSE_DETAILED_PROCESSING_RECORD)
    diags = [(d.location.line - LOFF, d.spelling) for d in tu.diagnostics
             if d.severity >= ci.Diagnostic.Error and d.location.file and os.path.basename(d.location.file.name) == "main.c"]
    want = {(k, n) for k, n in req["targets"]}
    found, errors = {}, []
    K = ci.TypeKind
    REC = (ci.CursorKind.STRUCT_DECL, ci.CursorKind.UNION_DECL)

    def walk(rtype, base, path, rows):
        for f in rtype.get_fields():
            if f.is_bitfield():
                raise RuntimeError("bit-field %s" % f.spelling)
            ft = f.type
            off = f.get_field_offsetof()
            if off < 0:
                raise RuntimeError("no offset for %s" % f.spelling)
            off = base + off // 8
            size = ft.get_size()
            et, count = ft, None
            if ft.kind in (K.CONSTANTARRAY, K.INCOMPLETEARRAY):
                et = ft.get_array_element_type(); count = ft.get_array_size()
            is_rec = et.get_canonical().get_declaration().kind in REC
            anon = f.spelling == "" or "(anonymous" in f.spelling or "(unnamed" in f.spelling
            p = path if anon else path + [f.spelling]
            if not anon:
                rows.append(dict(path=".".join(p), off=off, size=size, type=ft.spelling, count=count,
                                 line=f.location.line - LOFF, agg=is_rec))
            if is_rec:
                walk(et.get_canonical(), off, p, rows)

    def record(kind, name, decl, line):
        bad = [m for l, m in diags if decl.extent.start.line - LOFF <= l <= decl.extent.end.line - LOFF]
        if bad:
            errors.append("%s: %s" % (name, "; ".join(bad)))
        rows = []
        walk(decl.type, 0, [], rows)
        found[kind + " " + name] = dict(size=decl.type.get_size(), line=line, rows=rows)

    for c in tu.cursor.get_children():
        if not c.location.file or os.path.basename(c.location.file.name) != "main.c":
            continue
        if c.kind in REC and c.is_definition():
            k = "struct" if c.kind == ci.CursorKind.STRUCT_DECL else "union"
            if (k, c.spelling) in want:
                record(k, c.spelling, c, c.location.line - LOFF)
        elif c.kind == ci.CursorKind.TYPEDEF_DECL and ("typedef", c.spelling) in want:
            u = c.underlying_typedef_type.get_canonical().get_declaration()
            if u.kind in REC and u.is_definition():
                record("typedef", c.spelling, u, c.location.line - LOFF)
    json.dump(dict(found=found, errors=errors), sys.stdout)


def run_parse(text, spec):
    req = dict(text=text, prelude=spec["pre"], cdefs=spec.get("cdefs", []), pack1=spec.get("pack1", False), targets=spec["targets"])
    try:
        r = subprocess.run([sys.executable, "-I", os.path.abspath(__file__), "--worker"], input=json.dumps(req),
                           capture_output=True, text=True, timeout=PER_FILE_LIMIT)
    except subprocess.TimeoutExpired:
        raise Fail("libclang parse timed out for %s" % spec["paths"][0])
    if r.returncode != 0:
        raise Fail("libclang worker failed: %s" % r.stderr.strip()[-500:])
    out = json.loads(r.stdout)
    if out["errors"]:
        raise Fail("parse errors inside targets: %s" % out["errors"])
    return out["found"]


# ------------------------------------------------------------------------------- independent text pass
TYPE_SIZES = {}
for _n in "u8 __u8 uint8_t u_int8_t char unsigned_char UBYTE BYTE BT8".split():
    TYPE_SIZES[_n] = 1
for _n in "u16 __u16 __le16 __be16 uint16_t UWORD WORD UNICODE dtime ddate BT16".split():
    TYPE_SIZES[_n] = 2
for _n in "u32 __u32 __le32 __be32 uint32_t ULONG UDWORD DWORD LONG".split():
    TYPE_SIZES[_n] = 4
PACKED = re.compile(r"__attribute__\s*\(\(\s*packed\s*\)\)")


def cond_filter(body, defined):
    out, stack = [], []
    for line in body.split("\n"):
        m = re.match(r"\s*#\s*(ifdef|ifndef|else|endif|if)\b\s*(\w*)", line)
        if m:
            d, a = m.groups()
            if d == "ifdef": stack.append(a in defined)
            elif d == "ifndef": stack.append(a not in defined)
            elif d == "if": stack.append(False)
            elif d == "else": stack[-1] = not stack[-1]
            else: stack.pop()
            continue
        if all(stack):
            out.append(line)
    return "\n".join(out)


def match_brace(t, i):
    depth = 0
    for j in range(i, len(t)):
        if t[j] == "{": depth += 1
        elif t[j] == "}":
            depth -= 1
            if depth == 0: return j
    raise Fail("unbalanced braces")


def locate(text, kind, name):
    if kind in ("struct", "union"):
        for m in re.finditer(r"\b%s\s+%s\s*\{" % (kind, re.escape(name)), text):
            return text[m.end():match_brace(text, m.end() - 1)]
    else:
        for m in re.finditer(r"\btypedef\s+(?:struct|union)\s*\w*\s*\{", text):
            j = match_brace(text, m.end() - 1)
            tail = PACKED.sub("", text[j + 1:text.find(";", j)]).strip()
            if re.search(r"\b%s$" % re.escape(name), tail):
                return text[m.end():j]
    raise Fail("text pass: %s %s not found" % (kind, name))


def split_top(body):
    stmts, depth, cur = [], 0, []
    for ch in body:
        if ch == "{": depth += 1
        if ch == "}": depth -= 1
        if ch == ";" and depth == 0:
            stmts.append("".join(cur).strip()); cur = []
        else:
            cur.append(ch)
    if "".join(cur).strip():
        raise Fail("text pass: trailing text in body")
    return [s for s in stmts if s]


def eval_dim(expr, defs):
    e = expr
    for _ in range(5):
        e = re.sub(r"\b[A-Za-z_]\w*\b", lambda m: str(defs[m.group(0)]) if m.group(0) in defs else m.group(0), e)
    if not re.fullmatch(r"[\d\s+\-*()xXa-fA-F]+", e) or re.search(r"[g-wyzG-WYZ_]", e):
        raise Fail("text pass: cannot evaluate dimension %r" % expr)
    return eval(e)


def split_decl(d):
    m = re.match(r"^(\w+)\s*((?:\[[^\]]*\]\s*)*)", d.strip())
    if not m: raise Fail("text pass: bad declarator %r" % d)
    dims = re.findall(r"\[([^\]]*)\]", m.group(2))
    if len(dims) > 1: raise Fail("text pass: multi-dim array %r" % d)
    return m.group(1), (dims[0] if dims else None)


def type_size(typ, known):
    t = re.sub(r"\b(struct|union|const)\b", "", typ).strip().replace("unsigned char", "unsigned_char")
    t = re.sub(r"\s+", " ", t)
    if t in TYPE_SIZES: return TYPE_SIZES[t], []
    if t in known: return known[t]
    raise Fail("text pass: unknown type %r" % typ)


def layout(body, defs, known, defined):
    """Packed layout of a struct body -> (size, [(path tuple, off, size)])."""
    rows, off = [], 0
    for st in split_top(cond_filter(body, defined)):
        st = re.sub(r"\s+", " ", st)
        m = re.match(r"^(struct|union)\s*\w*\s*\{", st)
        if m:
            i = st.index("{"); j = match_brace(st, i)
            size, sub = layout_agg(m.group(1), st[i + 1:j], defs, known, defined)
            decl = PACKED.sub("", st[j + 1:]).strip()
            if not decl:
                rows += [(p, off + o, s) for p, o, s in sub]; off += size; continue
            nm, dims = split_decl(decl)
            total = size * (eval_dim(dims, defs) if dims else 1)
            rows.append(((nm,), off, total))
            rows += [((nm,) + p, off + o, s) for p, o, s in sub]
            off += total; continue
        st = re.sub(r"NONULLTERM", "", PACKED.sub("", st)).strip()
        decls = [d.strip() for d in st.split(",")]
        mm = re.match(r"^(.*?[\s\*])(\w+\s*(?:\[[^\]]*\]\s*)*)$", decls[0])
        if not mm: raise Fail("text pass: cannot parse %r" % st)
        tsize, sub = type_size(mm.group(1).strip(), known)
        decls[0] = mm.group(2)
        for d in decls:
            nm, dims = split_decl(d)
            total = tsize * (eval_dim(dims, defs) if dims else 1)
            rows.append(((nm,), off, total))
            rows += [((nm,) + p, off + o, s) for p, o, s in sub]
            off += total
    return off, rows


def layout_agg(kind, inner, defs, known, defined):
    if kind == "struct":
        return layout(inner, defs, known, defined)
    size, rows = 0, []
    for st in split_top(cond_filter(inner, defined)):
        s, r = layout(st + ";", defs, known, defined)
        size = max(size, s); rows += r
    return size, rows


def text_pass(text, spec, defs):
    known, res = {}, {}
    defined = set(spec.get("cdefs", []))
    for kind, name in spec["targets"]:
        body = locate(text, kind, name)
        size, rows = layout_agg("union" if kind == "union" else "struct", body, defs, known, defined)
        res[kind + " " + name] = (size, rows)
        known[name] = known["%s %s" % (kind, name)] = (size, rows)
    return res


def collect_defs(text):
    defs = {}
    for m in re.finditer(r"(?m)^[ \t]*#[ \t]*define[ \t]+(\w+)[ \t]+(\d+|0x[0-9a-fA-F]+)\b[ \t]*$", text):
        defs[m.group(1)] = int(m.group(2), 0)
    return defs


# ----------------------------------------------------------------------------------------------------- run
def build(src, tags, check):
    rows, found_all = [], {}
    for spec in SPECS:
        name = spec["src"]; tag = tags[name]
        raw, path_used, last = None, None, None
        for p in spec["paths"]:
            try:
                raw = src.read(name, p); path_used = p; break
            except Missing as e:
                last = e
        if raw is None:
            if tag_key(tag) < tag_key(spec["from_tag"]):
                rows.append(dict(item=spec["paths"][0], group=spec["prefix"] + "file", value="not present at %s" % tag,
                                 ref="%s:%s@%s" % (name, spec["paths"][0], tag), how="absent",
                                 notes="input required from %s" % spec["from_tag"]))
                continue
            raise last
        text = prepare(raw, spec)
        defs = collect_defs(text)
        pre = spec["pre"]
        for dfile, dname in spec.get("defs", []):
            v = define_value(src.read(name, dfile), dname)
            pre += "#define %s %s\n" % (dname, v); defs[dname] = int(v, 0)
        spec2 = dict(spec, pre=pre)
        found = run_parse(text, spec2)
        tp = text_pass(text, spec2, defs)
        suffix = "" if tag == DEFAULT_TAGS[name] else "@" + tag
        for kind, sname in spec["targets"]:
            k = kind + " " + sname
            if k not in found:
                raise Fail("struct not found by libclang: %s in %s" % (k, path_used))
            f = found[k]
            group = spec["prefix"] + sname
            ref = "%s:%s:%%d%s" % (name, path_used, suffix)
            rows.append(dict(item=("union " if kind == "union" else "struct ") + sname, group=group, value=str(f["size"]),
                             ref=ref % f["line"], how="libclang", notes="sizeof; " + spec["assume"]))
            tsize, trows = tp[k]
            tmap = {".".join(p): (o, s) for p, o, s in trows}
            pad = ""
            if tsize != f["size"] and spec.get("natural") and f["size"] == (tsize + 3) // 4 * 4:
                pad = "; sizeof %d = fields end at %d + %d tail padding (struct not packed)" % (f["size"], tsize, f["size"] - tsize)
                rows[-1]["notes"] += pad
            elif tsize != f["size"]:
                check.append("MISMATCH size %s: libclang %d text %d" % (group, f["size"], tsize))
            seen = set()
            for r in f["rows"]:
                seen.add(r["path"])
                tv = tmap.get(r["path"])
                if spec.get("natural") and tv and tv[0] == r["off"] and r["agg"] and r["size"] == (tv[1] + 3) // 4 * 4:
                    tv = (tv[0], r["size"])  # nested struct of a non-packed struct: tail padding to 4
                    r["note_pad"] = "; sizeof includes tail padding (struct not packed): fields end at %d" % (r["off"] + tmap[r["path"]][1])
                if tv != (r["off"], r["size"]):
                    check.append("MISMATCH %s.%s: libclang %s:%s text %s" % (group, r["path"], r["off"], r["size"], tmap.get(r["path"])))
                note = re.sub(r"\((?:unnamed|anonymous)[^)]*\)", "(anonymous)", r["type"])
                if r["count"] is not None: note += "; array, %d elements" % r["count"]
                if r["agg"]: note += "; nested struct/union member" + r.get("note_pad", "")
                rows.append(dict(item="%s.%s" % (sname, r["path"]), group=group, value="%d:%d" % (r["off"], r["size"]),
                                 ref=ref % r["line"], how="libclang", notes=note + "; " + spec["assume"]))
            if set(tmap) != seen:
                check.append("MISMATCH field set %s: only-text %s only-libclang %s" % (
                    group, sorted(set(tmap) - seen), sorted(seen - set(tmap))))
            found_all[group] = dict(size=f["size"], rows={r["path"]: (r["off"], r["size"]) for r in f["rows"]})
    return rows, found_all


# ---------------------------------------------------------------------------------------- cross-tree check
def meaning_tables():
    M = []
    def add(name, **trees): M.append((name, trees))
    cols = ["linux", "dosfs_bs", "dosfs_mkfs", "mtools", "kboot", "kbpb", "format"]
    G_START = [("fat_boot_sector", 0), ("dosfstools:boot_sector", 0), ("dosfstools:msdos_boot_sector", 0), ("mtools:bootsector_s", 0),
               ("freedos-kernel:boot", 0), None, ("freedos-format:STD_BS", 0)]
    G_BPB = [("fat_boot_sector", 0), ("dosfstools:boot_sector", 0), ("dosfstools:msdos_boot_sector", 0), ("mtools:bootsector_s", 0),
             ("freedos-kernel:boot", 0), ("freedos-kernel:bpb", 11), ("freedos-format:STD_BPB", 11)]
    def entries(vals, groups):
        return {lab: (g[0], v, g[1]) for lab, v, g in zip(cols, vals, groups) if v is not None and g is not None}
    start = [("jump", "ignored", "ignored", "boot_jump", "jump", "bt_jump", None, "jmp"),
             ("oem", "system_id", "system_id", "system_id", "banner", "bt_oem", None, "oem_id")]
    for m, *v in start: add(m, **entries(v, G_START))
    bpb = [  # linux, dosfstools boot_sector, mkfs msdos_boot_sector, mtools, kernel boot.bt_bpb, kernel bpb, format STD_BPB
        ("bytes_per_sector", "sector_size", "sector_size", "sector_size", "secsiz", "bt_bpb.bpb_nbyte", "bpb_nbyte", "bytes_per_sector"),
        ("sec_per_clus", "sec_per_clus", "cluster_size", "cluster_size", "clsiz", "bt_bpb.bpb_nsector", "bpb_nsector", "sectors_per_cluster"),
        ("reserved_sectors", "reserved", "reserved", "reserved", "nrsvsect", "bt_bpb.bpb_nreserved", "bpb_nreserved", "reserved_sectors"),
        ("fats", "fats", "fats", "fats", "nfat", "bt_bpb.bpb_nfat", "bpb_nfat", "number_of_fats"),
        ("root_entries", "dir_entries", "dir_entries", "dir_entries", "dirents", "bt_bpb.bpb_ndirent", "bpb_ndirent", "root_directory_entries"),
        ("total16", "sectors", "sectors", "sectors", "psect", "bt_bpb.bpb_nsize", "bpb_nsize", "total_sectors"),
        ("media", "media", "media", "media", "descr", "bt_bpb.bpb_mdesc", "bpb_mdesc", "media_descriptor"),
        ("fat16_len", "fat_length", "fat_length", "fat_length", "fatlen", "bt_bpb.bpb_nfsect", "bpb_nfsect", "sectors_per_fat"),
        ("secs_track", "secs_track", "secs_track", "secs_track", "nsect", "bt_bpb.bpb_nsecs", "bpb_nsecs", "sectors_per_cylinder"),
        ("heads", "heads", "heads", "heads", "nheads", "bt_bpb.bpb_nheads", "bpb_nheads", "number_of_heads"),
        ("hidden", "hidden", "hidden", "hidden", "nhs", "bt_bpb.bpb_hidden", "bpb_hidden", ("hidden_sectors_low", "hidden_sectors_high")),
        ("total32", "total_sect", "total_sect", "total_sect", "bigsect", "bt_bpb.bpb_huge", "bpb_huge", ("large_sector_count_low", "large_sector_count_high")),
    ]
    for m, *v in bpb: add(m, **entries(v, G_BPB))
    ext16 = [  # linux fat16.X, dosfstools boot_sector_16, mkfs ..vi.X, mtools labelBlock.X, kernel boot, format EXT_BS (disk 36)
        ("drive16", "fat16.drive_number", "drive_number", "fstype._oldfat.vi.drive_number", "ext.old.labelBlock.physdrive", "bt_drvno", "drive_number"),
        ("state16", "fat16.state", "boot_flags", "fstype._oldfat.vi.boot_flags", "ext.old.labelBlock.reserved", "bt_reserv", "reserved"),
        ("extsig16", "fat16.signature", "extended_sig", "fstype._oldfat.vi.ext_boot_sign", "ext.old.labelBlock.dos4", "bt_btid", "signature_byte"),
        ("volid16", "fat16.vol_id", "serial", "fstype._oldfat.vi.volume_id", "ext.old.labelBlock.serial", "bt_serialno", "serial_number"),
        ("label16", "fat16.vol_label", "label", "fstype._oldfat.vi.volume_label", "ext.old.labelBlock.label", "bt_volume", "volume_label"),
        ("fstype16", "fat16.fs_type", "fs_type", "fstype._oldfat.vi.fs_type", "ext.old.labelBlock.fat_type", "bt_fstype", "file_system_type"),
    ]
    for m, lin, d16, mk, mt, kb, fm in ext16:
        add(m, linux=("fat_boot_sector", lin, 0), dosfs_16=("dosfstools:boot_sector_16", d16, 0),
            dosfs_mkfs=("dosfstools:msdos_boot_sector", mk, 0), mtools=("mtools:bootsector_s", mt, 0),
            kboot=("freedos-kernel:boot", kb, 0), format=("freedos-format:EXT_BS", fm, 36))
    ext32 = [  # linux fat32.X, dosfstools boot_sector, mkfs fstype._fat32.X, mtools ext.fat32.X, kernel bpb, format FAT32_BPB (disk 36)
        ("fatsz32", "fat32.length", "fat32_length", "fstype._fat32.fat32_length", "ext.fat32.bigFat", "bpb_xnfsect", ("fat_size_low", "fat_size_high")),
        ("flags32", "fat32.flags", "flags", "fstype._fat32.flags", "ext.fat32.extFlags", "bpb_xflags", "ext_flags"),
        ("version32", "fat32.version", "version", "fstype._fat32.version", "ext.fat32.fsVersion", "bpb_xfsversion", "file_system_version"),
        ("rootclus32", "fat32.root_cluster", "root_cluster", "fstype._fat32.root_cluster", "ext.fat32.rootCluster", "bpb_xrootclst", ("root_dir_start_low", "root_dir_start_high")),
        ("infosec32", "fat32.info_sector", "info_sector", "fstype._fat32.info_sector", "ext.fat32.infoSector", "bpb_xfsinfosec", "info_sector_number"),
        ("backup32", "fat32.backup_boot", "backup_boot", "fstype._fat32.backup_boot", "ext.fat32.backupBoot", "bpb_xbackupsec", "backup_boot_sector"),
        ("reserved32", "fat32.reserved2", "reserved2", "fstype._fat32.reserved2", ("ext.fat32.reserved", "ext.fat32.reserved2"), None, "reserved_1"),
        ("drive32", "fat32.drive_number", "drive_number", "fstype._fat32.vi.drive_number", "ext.fat32.labelBlock.physdrive", None, None),
        ("state32", "fat32.state", "boot_flags", "fstype._fat32.vi.boot_flags", "ext.fat32.labelBlock.reserved", None, None),
        ("extsig32", "fat32.signature", "extended_sig", "fstype._fat32.vi.ext_boot_sign", "ext.fat32.labelBlock.dos4", None, None),
        ("volid32", "fat32.vol_id", "serial", "fstype._fat32.vi.volume_id", "ext.fat32.labelBlock.serial", None, None),
        ("label32", "fat32.vol_label", "label", "fstype._fat32.vi.volume_label", "ext.fat32.labelBlock.label", None, None),
        ("fstype32", "fat32.fs_type", "fs_type", "fstype._fat32.vi.fs_type", "ext.fat32.labelBlock.fat_type", None, None),
    ]
    for m, lin, d32, mk, mt, kb, fm in ext32:
        t = dict(linux=("fat_boot_sector", lin, 0), dosfs_bs=("dosfstools:boot_sector", d32, 0),
                 dosfs_mkfs=("dosfstools:msdos_boot_sector", mk, 0), mtools=("mtools:bootsector_s", mt, 0))
        if kb: t["kbpb"] = ("freedos-kernel:bpb", kb, 11)
        if fm: t["format"] = ("freedos-format:FAT32_BPB", fm, 36)
        add(m, **t)
    add("format_ext_bs_fat32_drive", linux=("fat_boot_sector", "fat32.drive_number", 0), format=("freedos-format:EXT_BS", "drive_number", 64))
    add("format_ext_bs_fat32_fstype", linux=("fat_boot_sector", "fat32.fs_type", 0), format=("freedos-format:EXT_BS", "file_system_type", 64))
    dirm = [  # linux msdos_dir_entry, dosfstools DIR_ENT, dosfstools msdos_dir_entry, mtools directory, kernel dirent
        ("d_name", "name", "name", "name", ("name", "ext"), "dir_name"),
        ("d_attr", "attr", "attr", "attr", "attr", "dir_attrib"), ("d_lcase", "lcase", "lcase", "lcase", "Case", "dir_case"),
        ("d_ctime_cs", "ctime_cs", "ctime_ms", "ctime_cs", "ctime_ms", "dir_crtimems"),
        ("d_ctime", "ctime", "ctime", "ctime", "ctime", "dir_crtime"), ("d_cdate", "cdate", "cdate", "cdate", "cdate", "dir_crdate"),
        ("d_adate", "adate", "adate", "adate", "adate", "dir_accdate"), ("d_starthi", "starthi", "starthi", "starthi", "startHi", "dir_start_high"),
        ("d_time", "time", "time", "time", "time", "dir_time"), ("d_date", "date", "date", "date", "date", "dir_date"),
        ("d_start", "start", "start", "start", "start", "dir_start"), ("d_size", "size", "size", "size", "size", "dir_size"),
    ]
    for m, lin, de, dm, mt, kd in dirm:
        add(m, linux=("msdos_dir_entry", lin, 0), dosfs_DIR_ENT=("dosfstools:DIR_ENT", de, 0),
            dosfs_msdos_dir_entry=("dosfstools:msdos_dir_entry", dm, 0), mtools=("mtools:directory", mt, 0),
            kernel=("freedos-kernel:dirent", kd, 0))
    lfn = [("l_id", "id", "lfn_id"), ("l_name0_4", "name0_4", "lfn_name0_4"), ("l_attr", "attr", "lfn_attrib"),
           ("l_reserved", "reserved", "lfn_reserved1"), ("l_checksum", "alias_checksum", "lfn_checksum"),
           ("l_name5_10", "name5_10", "lfn_name5_10"), ("l_start", "start", "lfn_reserved2"), ("l_name11_12", "name11_12", "lfn_name11_12")]
    for m, lin, kl in lfn:
        add(m, linux=("msdos_dir_slot", lin, 0), kernel=("freedos-kernel:lfn_entry", kl, 0))
    fsi = [  # linux fat_boot_fsinfo, dosfstools info_sector, mkfs fat32_fsinfo (struct at sector offset 480), mtools, kernel fsinfo (at 484)
        ("fsi_sig1", "signature1", "magic", None, "signature1", None),
        ("fsi_sig2", "signature2", "signature", "signature", "signature2", "fi_signature"),
        ("fsi_free", "free_clusters", "free_clusters", "free_clusters", "count", "fi_nfreeclst"),
        ("fsi_next", "next_cluster", "next_cluster", "next_cluster", "pos", "fi_cluster"),
    ]
    for m, lin, di, mk, mt, kf in fsi:
        t = dict(linux=("fat_boot_fsinfo", lin, 0), dosfs_info=("dosfstools:info_sector", di, 0),
                 mtools=("mtools:InfoSector_t", mt, 0))
        if mk: t["dosfs_mkfs"] = ("dosfstools:fat32_fsinfo", mk, 480)
        if kf: t["kernel"] = ("freedos-kernel:fsinfo", kf, 484)
        add(m, **t)
    return M


def cross_check(found, out_lines):
    n = 0
    def get(g, path, base):
        if g not in found: return "group %s not parsed" % g
        got = []
        for p in (path if isinstance(path, tuple) else (path,)):
            r = found[g]["rows"].get(p)
            if r is None: return "missing field %s.%s" % (g, p)
            got.append(r)
        return (base + got[0][0], sum(s for _, s in got))
    for meaning, trees in meaning_tables():
        ref = get(*trees["linux"])
        if not isinstance(ref, tuple):
            out_lines.append("NOTE %s: linux reference unavailable (%s)" % (meaning, ref)); continue
        for lab, (g, p, b) in trees.items():
            if lab == "linux": continue
            if g not in found:
                out_lines.append("NOTE %s: %s not compared (group not parsed at these tags)" % (meaning, g)); continue
            v = get(g, p, b)
            n += 1
            if v != ref:
                out_lines.append("DISAGREE %-14s %-12s %-30s %-34s got %s, linux %d:%d (disk offset:size)" % (
                    meaning, lab, g, p if isinstance(p, str) else "+".join(p), v if not isinstance(v, tuple) else "%d:%d" % v, *ref))
    return n


def known_totals(found, out):
    want = {"fat_boot_sector": 92, "fat_boot_fsinfo": 512, "msdos_dir_entry": 32, "msdos_dir_slot": 32}
    frows = found.get("fat_boot_sector", {}).get("rows", {})
    if "fat32.fs_type" not in frows and "fat32_length" in frows and "reserved2" in frows:
        # handled older form (linux before fat16/fat32 sub-structs, e.g. v2.6.12): the struct holds the common BPB (36 bytes)
        # and the FAT32-only fields as flat members (fat32_length .. reserved2, 28 bytes); no FAT16 extension, no tail padding
        want["fat_boot_sector"] = 64
        r2 = frows["reserved2"]
        out.append("fat_boot_sector (flat FAT32-only form): reserved2 ends at %d (header layout 36 + 28 = 64)" % (r2[0] + r2[1]))
        f32 = None
        bad0 = [] if r2[0] + r2[1] == 64 else ["MISMATCH fat_boot_sector.reserved2 ends at %d, header layout 64" % (r2[0] + r2[1])]
        bad = list(bad0)
        for g, s in want.items():
            got = found.get(g, {}).get("size")
            out.append("total %s = %s (header-derived %d)" % (g, got, s))
            if got is not None and got != s:
                bad.append("MISMATCH total %s: %d, header-derived %d" % (g, got, s))
        return bad
    f32 = frows.get("fat32.fs_type")
    out.append("fat_boot_sector.fat32 ends at %s (last leaf fat32.fs_type; header layout 36 + 54 = 90; sizeof 92 with tail padding)" % (f32 and f32[0] + f32[1]))
    if f32 and f32[0] + f32[1] != 90:
        bad0 = ["MISMATCH fat_boot_sector.fat32 ends at %d, header layout 90" % (f32[0] + f32[1])]
    else:
        bad0 = []
    bad = list(bad0)
    for g, s in want.items():
        got = found.get(g, {}).get("size")
        out.append("total %s = %s (header-derived %d)" % (g, got, s))
        if got is not None and got != s:
            bad.append("MISMATCH total %s: %d, header-derived %d" % (g, got, s))
    return bad


def main():
    if "--worker" in sys.argv:
        return worker_main()
    ap = argparse.ArgumentParser()
    ap.add_argument("--src-root", default=os.environ.get("CORPUS_SRC") or os.path.expanduser("~/.cache/corpus-src"))
    ap.add_argument("--out", required=True)
    ap.add_argument("--at-tag", default="")
    ap.add_argument("--self-check-file")
    a = ap.parse_args()
    try:
        tags = dict(DEFAULT_TAGS)
        for p in filter(None, a.at_tag.split(",")):
            if "=" in p:
                k, v = p.split("=", 1)
                if k not in tags: raise Fail("unknown source %s" % k)
                tags[k] = v
            else:
                for k in tags:
                    if os.path.isdir(os.path.join(a.src_root, k, p)) or find_checkout(a.src_root, k, p):
                        tags[k] = p
        src = Sources(a.src_root, tags)
        check = []
        rows, found = build(src, tags, check)
        info = []
        check += known_totals(found, info)
        findings = []
        ncmp = cross_check(found, findings)
        nstruct = sum(1 for r in rows if r["item"].startswith(("struct ", "union ")))
        nabs = sum(1 for r in rows if r["how"] == "absent")
        nfields = len(rows) - nstruct - nabs
        if nfields != sum(len(found[g]["rows"]) for g in found):
            check.append("MISMATCH row count: %d field rows vs %d fields found" % (nfields, sum(len(found[g]["rows"]) for g in found)))
        keys = set()
        for r in rows:
            r["key"] = "|".join([r["item"], r["group"], r["value"]])
            if r["key"] in keys: check.append("MISMATCH duplicate key %s" % r["key"])
            keys.add(r["key"])
        nfind = sum(1 for l in findings if l.startswith("DISAGREE"))
        scf = a.self_check_file or os.path.join(os.path.dirname(os.path.abspath(a.out)), "self-check.txt")
        os.makedirs(os.path.dirname(os.path.abspath(scf)), exist_ok=True)
        with open(scf, "w", encoding="utf-8") as f:
            f.write("struct-fields self-check (tags %s)\n" % ", ".join("%s=%s" % kv for kv in sorted(tags.items())))
            f.write("rows %d (struct rows %d, field rows %d, absent rows %d); structs parsed %d; cross-tree comparisons %d\n" % (
                len(rows), nstruct, nfields, nabs, len(found), ncmp))
            f.write("\n".join(info) + "\n")
            f.write("failures: %d\n%s" % (len(check), "\n".join(check) + ("\n" if check else "")))
            f.write("findings (disagreements by field meaning; not failures): %d\n%s\n" % (nfind, "\n".join(findings)))
        if check:
            raise Fail("self-check failed: %s (see %s)" % (check[:3], scf))
        os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
        with open(a.out, "w", encoding="utf-8", newline="\n") as f:
            f.write("item\tgroup\tvalue\tkey\tref\thow\tnotes\n")
            for r in rows:
                f.write("\t".join(str(r[c]).replace("\t", " ").replace("\n", " ") for c in
                                  ("item", "group", "value", "key", "ref", "how", "notes")) + "\n")
        print("ok: %d rows (%d field rows, %d absent), %d structs, self-check ok, %d findings" % (
            len(rows), nfields, nabs, len(found), nfind))
        return 0
    except Fail as e:
        print("ERROR: %s" % e, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
