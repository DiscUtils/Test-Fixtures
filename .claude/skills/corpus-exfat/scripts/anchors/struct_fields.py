#!/usr/bin/env python3
"""exFAT struct fields of the open implementations, with libclang (nothing from the host's headers is read).

Run: ~/.venvs/corpus/Scripts/python.exe -I struct_fields.py --out <struct-fields.tsv> [--src-root DIR] [--at-tag NAME=TAG,..]
     --src-root defaults to $CORPUS_SRC (else ~/.cache/corpus-src); layout <src-root>/<name>/<tag>.
Needs: python libclang; git only for --at-tag of a tag that has no cached folder.
Columns: item (struct, other trees prefixed "<tree>:"), group (field path), value OFFSET:SIZE in bytes, key, ref, how, notes.
Self-check: fields found by libclang against a plain text count of member declarators; mismatch exits non-zero.
This file also holds the source reading shared with constants.py.
"""
import argparse, os, re, subprocess, sys
from pathlib import Path
import clang.cindex as ci

PINNED = {"linux": "v7.3", "exfatprogs": "1.4.5", "exfat": "v1.4.0"}
# (tree, path, structs or None for all, REQUIRED_FROM tag)
INPUTS = [
    ("linux", "fs/exfat/exfat_raw.h", None, "v5.7"),
    ("exfatprogs", "include/exfat_ondisk.h", None, "1.0.1"),
    ("exfatprogs", "mkfs/mkfs.h", ("exfat_guid",), "1.4.5"),  # its GPT structs are out of scope
    ("exfat", "libexfat/exfatfs.h", None, "v1.0.0"),
]
HEADER = "item\tgroup\tvalue\tkey\tref\thow\tnotes"


def die(msg):
    sys.exit("error: " + msg)


def vkey(tag):
    return tuple(int(x) for x in re.findall(r"\d+", tag))


class Sources:
    def __init__(self, root, at):
        self.root = Path(root)
        self.tags = dict(PINNED)
        for part in filter(None, (at or "").split(",")):
            name, tag = part.split("=", 1)
            if name not in PINNED:
                die("unknown tree " + name)
            self.tags[name] = tag
        for n, t in self.tags.items():
            if not (self.root / n / t).is_dir():
                repo = self.root / n / PINNED[n]
                r = subprocess.run(["git", "-C", str(repo), "rev-parse", "--verify", t + "^{commit}"],
                                   capture_output=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
                if r.returncode:
                    die(f"tag {t} of {n} not available")

    def read(self, name, path):
        """Text of a file at the chosen tag, or None if the tag has no such file."""
        tag = self.tags[name]
        d = self.root / name / tag
        if d.is_dir():
            f = d / path
            return f.read_text("utf-8", "replace") if f.is_file() else None
        r = subprocess.run(["git", "-C", str(self.root / name / PINNED[name]), "show", f"{tag}:{path}"],
                           capture_output=True, timeout=300, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        if r.returncode:
            err = r.stderr.decode("utf-8", "replace")
            if "does not exist" in err or "exists on disk" in err:
                return None
            die(f"git show {tag}:{path}: {err.strip()}")
        return r.stdout.decode("utf-8", "replace")

    def required(self, name, req):
        return vkey(self.tags[name]) >= vkey(req)


V = "/virtual_stubs"
INTS = """typedef unsigned char uint8_t; typedef unsigned short uint16_t; typedef unsigned int uint32_t;
typedef unsigned long long uint64_t; typedef signed char int8_t; typedef short int16_t; typedef int int32_t;
typedef long long int64_t; typedef unsigned long size_t;
typedef uint8_t __u8; typedef uint16_t __u16; typedef uint32_t __u32; typedef uint64_t __u64;
typedef uint16_t __le16; typedef uint32_t __le32; typedef uint64_t __le64; typedef uint16_t __be16;
typedef uint32_t __be32; typedef uint64_t __be64;
"""
# stands in for every #include of the parsed header: no header of this machine is read
PROLOGUE = INTS + """#define __packed __attribute__((packed))
#define PACKED __attribute__((packed))
#define STATIC_ASSERT(c) _Static_assert(c, #c)
#define bool _Bool
typedef uint16_t le16_t; typedef uint32_t le32_t; typedef uint64_t le64_t;
"""


def parse(src, tree, path, text):
    """Returns the translation unit, its file name and the number of lines put before the header."""
    main = f"{V}/{Path(path).name}"
    body = re.sub(r"^[ \t]*#[ \t]*include.*$", "", text, flags=re.M)
    args = ["-x", "c", "-std=gnu11", "--target=x86_64-linux-gnu", "-nostdinc"]
    tu = ci.Index.create().parse(main, args=args, unsaved_files=[(main, PROLOGUE + body)])
    errs = [str(d) for d in tu.diagnostics if d.severity >= 3]
    # mkfs.h also declares in-memory items that need other headers: only its wanted structs are checked
    if errs and not path.endswith("mkfs.h"):
        die(f"{tree}:{path}: {errs[0]}")
    return tu, main, PROLOGUE.count("\n")


def clean(text):
    text = re.sub(r"/\*.*?\*/|//[^\n]*", lambda m: "\n" * m.group().count("\n"), text, flags=re.S)
    return re.sub(r"^[ \t]*#(?:.*\\\n)*.*$", lambda m: "\n" * m.group().count("\n"), text, flags=re.M)


def text_count(text, wanted):
    """Member declarators inside the braces of each top-level struct definition."""
    text = clean(text)
    text = re.sub(r"__attribute__\s*\(\(\w+\)\)|__packed\b|\bPACKED\b", "", text)
    total = 0
    for m in re.finditer(r"^struct\s+(\w+)\s*\{", text, flags=re.M):
        if wanted and m.group(1) not in wanted:
            continue
        depth, stmt, i = 1, "", m.end()
        while depth:
            c = text[i]
            if c == "{":
                depth, stmt = depth + 1, ""
            elif c == "}":
                depth, stmt = depth - 1, ""
            elif c == ";":
                if stmt.strip():
                    total += stmt.count(",") + 1
                stmt = ""
            else:
                stmt += c
            i += 1
    return total


def walk(cursor, base, prefix, out, seen):
    for f in cursor.type.get_fields() if cursor.kind != ci.CursorKind.FIELD_DECL else []:
        field(f, base, prefix, out, seen)


def field(f, base, prefix, out, seen):
    bit = base + f.get_field_offsetof()
    name = f.spelling
    anon = not name or "(" in name
    t = f.type.get_canonical()
    size = t.get_size()
    path = prefix if anon else prefix + name
    if not anon:
        if size < 0:
            die(f"no size for {path}")
        value = f"{bit // 8}:{size}"
        note = f.type.spelling.replace("\t", " ")
        note = re.sub(r" at /virtual_stubs[^)]*", "", note)
        if f.is_bitfield():
            note += f" bits {bit % 8}+{f.get_bitfield_width()}"
        out.append((path, value, f.location.line, note))
        seen.add((f.location.line, name))
    sep = "" if anon else "."
    if t.kind == ci.TypeKind.RECORD:
        for c in t.get_fields():
            field(c, bit, path + sep, out, seen)
    elif t.kind == ci.TypeKind.CONSTANTARRAY and t.element_type.get_canonical().kind == ci.TypeKind.RECORD:
        for c in t.element_type.get_canonical().get_fields():
            field(c, bit, path + "[0].", out, seen)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src-root", default=os.environ.get("CORPUS_SRC", str(Path.home() / ".cache/corpus-src")))
    ap.add_argument("--out", required=True)
    ap.add_argument("--at-tag")
    a = ap.parse_args()
    src = Sources(a.src_root, a.at_tag)
    rows, found, counted, per = [], 0, 0, {}
    for tree, path, wanted, req in INPUTS:
        pre = "" if tree == "linux" else tree + ":"
        text = src.read(tree, path)
        if text is None:
            if src.required(tree, req):
                die(f"{tree}:{path} missing at {src.tags[tree]}")
            rows.append((pre + path, "(not present)", "", f"{tree}:{path}:0", "libclang", "not present at " + src.tags[tree]))
            continue
        tu, mainfile, skew = parse(src, tree, path, text)
        seen, names = set(), []
        for c in tu.cursor.get_children():
            if c.kind != ci.CursorKind.STRUCT_DECL or not c.is_definition() or str(c.location.file).replace("\\", "/") != mainfile:
                continue
            if wanted and c.spelling not in wanted:
                continue
            names.append(c.spelling)
            out = []
            for f in c.type.get_fields():
                field(f, 0, "", out, seen)
            ref = lambda line: f"{tree}:{path}:{line - skew}"
            rows.append((pre + c.spelling, "(sizeof)", f"0:{c.type.get_size()}", ref(c.location.line), "libclang", ""))
            rows += [(pre + c.spelling, g, v, ref(line), "libclang", n) for g, v, line, n in out]
        if not names or (wanted and set(wanted) - set(names)):
            die(f"{tree}:{path}: structs missing")
        n = text_count(text, wanted)
        per[tree] = per.get(tree, 0) + len(seen)
        found += len(seen)
        counted += n
        if n != len(seen):
            die(f"self-check {tree}:{path}: libclang {len(seen)} fields, text scan {n}")
    lines = [HEADER]
    keys = set()
    for item, group, value, ref, how, note in rows:
        key = f"{item}|{group}|{value}"
        if key in keys:
            die("duplicate key " + key)
        keys.add(key)
        lines.append("\t".join((item, group, value, key, ref, how, note)))
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines) + "\n", "utf-8", newline="\n")
    print(f"rows {len(rows)}; declared fields libclang {found} = text {counted}; per tree {per}; tags {src.tags}")


if __name__ == "__main__":
    main()
