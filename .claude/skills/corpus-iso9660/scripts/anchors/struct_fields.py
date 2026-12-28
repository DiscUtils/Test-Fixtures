#!/usr/bin/env python
"""On-disk struct fields (OFFSET:SIZE) of ISO 9660 / Rock Ridge / El Torito from the pinned sources, with libclang.

Run:  python -I struct_fields.py [--src-root DIR] [--repo-root DIR] [--out FILE] [--at-tag NAME=TAG[,NAME=TAG]]
Needs: the libclang python package. Sources under <src-root>/<name>/<tag> (tags from catalog/iso9660/sources.json); a tag not
cached is read with `git show` from a checkout under <src-root>/<name>/.
Method: the struct blocks are cut out of each header (line numbers kept, everything else blanked), given a small preamble
(__u8, ISODCL, BP ...) and parsed by libclang; offsets and sizes are clang's record layout.
Primary tree (linux: rock.h, iso_fs.h) unprefixed; other trees `tree:struct`, only for structures linux does not define.
Self-check: fields counted a second way (member-terminating `;` in the cut text) and, per struct without union, sum of sizes
against struct size. Exit 1 on a mismatch, 2 on a missing input or a parse failure.
"""
import argparse, json, os, re, subprocess, sys
from pathlib import Path
import clang.cindex as ci

# (source, [(required_from, path), ...newest first], struct filter or None)
TARGETS = [
    ("linux", [("v2.6.12", "include/uapi/linux/iso_fs.h"), ("v2.6.12", "include/linux/iso_fs.h")], None),
    ("linux", [("v2.6.12", "fs/isofs/rock.h")], None),
    ("cdrkit", [("1.1.11", "genisoimage/iso9660.h")],
     {"eltorito_boot_descriptor", "eltorito_validation_entry", "eltorito_defaultboot_entry"}),
    ("src", [("netbsd-10-branch-867ccd5d", "usr.sbin/makefs/cd9660/cd9660_eltorito.h")],
     {"_boot_volume_descriptor", "_boot_catalog_validation_entry", "_boot_catalog_initial_entry",
      "_boot_catalog_section_header", "_boot_catalog_section_entry", "_boot_catalog_section_entry_extension"}),
    ("libisofs", [("release-1.5.8.pl02", "libisofs/eltorito.h")],
     {"el_torito_validation_entry", "el_torito_default_entry", "el_torito_section_header", "el_torito_section_entry"}),
    ("src", [("netbsd-10-branch-867ccd5d", "sys/fs/cd9660/iso.h")], {"iso_extended_attributes"}),
]
PREAMBLE = """typedef unsigned char __u8; typedef unsigned char u_char; typedef unsigned char uint8_t;
typedef unsigned short __u16; typedef unsigned int __u32; typedef unsigned short uint16_t; typedef unsigned int uint32_t;
#define ISODCL(from, to) (to - from + 1)
#define BP(a,b) [(b) - (a) + 1]
#define __packed __attribute__((packed))
#define __counted_by(x)
"""
START = re.compile(r"^(?:typedef\s+)?struct\s*(\w*)\s*\{", re.M)


def die(msg):
    print("error: " + msg, file=sys.stderr)
    sys.exit(2)


def blocks(text, filt):
    """[(name, start, end)] of top-level struct definitions (end includes the closing `;`)."""
    bare = re.sub(r"/\*.*?\*/|//[^\n]*", lambda m: re.sub(r"[^\n]", " ", m.group(0)), text, flags=re.S)
    res = []
    for m in START.finditer(bare):
        depth, i = 1, m.end()
        while depth and i < len(bare):
            depth += {"{": 1, "}": -1}.get(bare[i], 0)
            i += 1
        end = bare.index(";", i) + 1
        name = m.group(1) or bare[i:end - 1].strip()
        if filt is None or name in filt:
            res.append((name, m.start(), end))
    return bare, res


def rec_walk(t, base, out, prefix=""):
    for f in t.get_fields():
        off = base + f.get_field_offsetof() // 8
        out.append((prefix + f.spelling, off, f.type, f))
        d = f.type.get_canonical().get_declaration()
        if f.type.get_canonical().kind == ci.TypeKind.RECORD and (d.is_anonymous() or d.spelling.startswith("(") or not d.spelling):
            rec_walk(f.type.get_canonical(), off, out, prefix + f.spelling + ".")


def load(root, name, tag, rel):
    p = root / name / tag / rel
    if p.is_file():
        return p.read_text(encoding="latin-1")
    for co in sorted((root / name).glob("*")):
        if (co / ".git").exists():
            r = subprocess.run(["git", "-C", str(co), "show", f"{tag}:{rel}"], capture_output=True,
                               creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            if r.returncode == 0:
                return r.stdout.decode("latin-1")
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src-root")
    ap.add_argument("--repo-root", default=".")
    ap.add_argument("--out")
    ap.add_argument("--at-tag", action="append", default=[])
    a = ap.parse_args()
    root = Path(a.src_root or os.environ.get("CORPUS_SRC") or Path.home() / ".cache" / "corpus-src")
    srcs = json.loads((Path(a.repo_root) / "catalog/iso9660/sources.json").read_text(encoding="utf-8"))["sources"]
    tags = {s["name"]: s["tag"] for s in srcs if "tag" in s}
    for kv in a.at_tag:
        for one in kv.split(","):
            k, v = one.split("=", 1)
            tags[k] = v
    out = Path(a.out or Path(a.repo_root) / ".corpus-work/iso9660/lists/on-disk/struct-fields.tsv")
    idx = ci.Index.create()
    rows, bad, nstruct = [], [], 0
    for src, paths, filt in TARGETS:
        tag = tags.get(src) or die(f"no tag for {src}")
        for _, rel in paths:
            text = load(root, src, tag, rel)
            if text is not None:
                break
        else:
            die(f"missing input {src}@{tag}: {[p for _, p in paths]}")
        bare, bl = blocks(text, filt)
        if not bl or (filt and {b[0] for b in bl} != filt):
            die(f"{src}:{rel}: structs not found: {sorted((filt or set()) - {b[0] for b in bl})}")
        keep = [c if c == "\n" else " " for c in text]
        for _, s, e in bl:
            keep[s:e] = text[s:e]
        body = "".join(keep)
        pre_lines = PREAMBLE.count("\n")
        tu = idx.parse("x.c", args=["-x", "c", "-std=gnu11", "--target=x86_64-linux-gnu"], unsaved_files=[("x.c", PREAMBLE + body)])
        errs = [d for d in tu.diagnostics if d.severity >= 3]
        if errs:
            die(f"parse {src}:{rel}: {errs[0]}")
        found = {}
        for c in tu.cursor.get_children():
            if c.kind == ci.CursorKind.STRUCT_DECL and c.is_definition():
                found[c.spelling] = c
        for name, s, e in bl:
            decl = found.get(name)
            if decl is None:
                die(f"{src}:{rel}: no declaration for {name}")
            nstruct += 1
            fl = []
            rec_walk(decl.type, 0, fl)
            size = decl.type.get_size()
            item = name if src == "linux" else f"{src}:{name}"
            total = 0
            for fname, off, t, f in fl:
                tc = t.get_canonical()
                var = tc.kind == ci.TypeKind.INCOMPLETEARRAY
                fsz = "var" if var else t.get_size()
                if not var and "." not in fname:
                    total += fsz
                line = f.location.line - pre_lines
                src_line = text.split("\n")[line - 1]
                cm = re.search(r"/\*\s*(.*?)\s*\*/", src_line)
                decl_text = re.sub(r"/\*.*?\*/", "", src_line).strip()
                notes = f"decl: {decl_text}; struct_size {size}; tag {tag}" + (f"; comment: {cm.group(1)}" if cm else "")
                rows.append((fname, item, f"{off}:{fsz}", f"{src}:{rel}:{line}", "libclang", notes))
            second = bare[s:e].count(";") - 1
            if second != len(fl):
                bad.append(f"{item}: libclang {len(fl)} fields, text scan {second}")
            if "union" not in bare[s:e] and total != size:
                bad.append(f"{item}: field sizes {total} != struct size {size}")
    lines = ["item\tgroup\tvalue\tkey\tref\thow\tnotes"]
    keys = set()
    for r in rows:
        key = "|".join(r[:3])
        if key in keys:
            bad.append("duplicate key " + key)
        keys.add(key)
        lines.append("\t".join(x.replace("\t", " ") for x in r[:3] + (key,) + r[3:]))
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print(f"structs={nstruct} rows={len(rows)} mismatches={len(bad)} out={out}")
    if bad:
        print("\n".join(bad[:15]))
        sys.exit(1)


if __name__ == "__main__":
    main()
