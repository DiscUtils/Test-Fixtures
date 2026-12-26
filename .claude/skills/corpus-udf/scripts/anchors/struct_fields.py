#!/usr/bin/env python
"""Extract every on-disk struct field (offset, size) for UDF from the pinned sources with libclang.

Run:  ~/.venvs/corpus/Scripts/python.exe -I struct_fields.py SRC_ROOT REPO_ROOT [--at-tag SRC=TAG ...] [--out FILE]
Needs: libclang python package; sources under SRC_ROOT/<name>/<tag> (default tags from REPO_ROOT/catalog/udf/sources.json).
Default output: REPO_ROOT/.corpus-work/udf/lists/on-disk/struct-fields.tsv. Exit non-zero on a missing input or failed self-check.
Layout comes from clang's computed record layout (x86_64, packing attributes honoured); no regex on structs.
Self-check: per struct, fixed field sizes + gaps + tail == struct size, and fields counted again by walking the declaration.
Needs a stub dir ../stub/linux/types.h next to scripts/ (maps <linux/types.h> to stdint).
"""
import sys, os, json, re, argparse, glob
import clang.cindex as ci

HERE = os.path.dirname(os.path.abspath(__file__))
STUB = next(p for p in (os.path.join(os.path.dirname(HERE), "stub"), os.path.join(HERE, "stub"), os.path.join(os.path.dirname(os.path.dirname(HERE)), "stub")) if os.path.isdir(p))
TARGETS = [
    ("linux", "fs/udf/ecma_167.h", None),
    ("linux", "fs/udf/osta_udf.h", None),
    ("udftools", "include/ecma_167.h", None),
    ("udftools", "include/osta_udf.h", None),
    ("udftools", "include/libudffs.h", {"mbr", "mbr_partition"}),
    ("src", "sys/fs/udf/ecma167-udf.h", None),
    ("cdrkit", "genisoimage/udf_fs.h", None),
]
LEN_SIB = {
    "impuse": ["lengthofimpuse", "lengthofimplementationuse", "lengthimpuse", "l_iu"],
    "implementationuse": ["lengthofimpuse", "lengthofimplementationuse", "l_iu"],
    "fileident": ["lengthfileident", "l_fi"],
    "fileid": ["lengthfileident", "l_fi"],
    "allocdescs": ["lengthallocdescs", "l_ad"],
    "allocdesc": ["lengthallocdescs", "l_ad"],
    "extendedattr": ["lengthextendedattr", "l_ea"],
    "extattr": ["lengthextendedattr", "l_ea"],
    "partitionmaps": ["nummaps", "numpartitionmaps", "maptablelength"],
    "partmaps": ["nummaps", "numpartitionmaps", "maptablelength"],
    "freespacetable": ["numpartitions", "numberofpartitions"],
    "sizetable": ["numpartitions", "numberofpartitions"],
}


def norm(s):
    return re.sub(r"[^a-z0-9]", "", s.lower())


def tail_note(fname, sibs):
    n = norm(fname)
    cands = [norm(c) for c in LEN_SIB.get(n, [])]
    for s in sibs:
        if norm(s) in cands:
            how = "length in sibling field " + s
            if n.startswith("fileid"):
                how += "; FID total padded to a multiple of 4"
            return how
    gen = [s for s in sibs if re.search(r"len|num|count", s, re.I)]
    if gen:
        return "length from a sibling count/length field (candidates: " + ", ".join(gen) + ")"
    return "no length field in struct: runs to end of descriptor (tag descriptorCRCLength / block size)"


def unnamed(f):
    return f.spelling == "" or "(anonymous" in f.spelling or "(unnamed" in f.spelling


def is_anon_rec(t):
    tc = t.get_canonical()
    if tc.kind != ci.TypeKind.RECORD:
        return False
    d = tc.get_declaration()
    return d.spelling == "" or d.is_anonymous() or d.spelling.startswith("(")


def walk(rec_type, base, out, prefix=""):
    """Rows for every field; members of an unnamed struct/union member are flattened (unnamed member) or
    listed after their container row with a dotted prefix (named member of an unnamed type)."""
    for f in rec_type.get_fields():
        off = base + f.get_field_offsetof() // 8
        t = f.type
        if unnamed(f):
            if t.get_canonical().kind == ci.TypeKind.RECORD:
                walk(t.get_canonical(), off, out, prefix)
            continue
        out.append((prefix + f.spelling, off, t, f))
        if is_anon_rec(t):
            walk(t.get_canonical(), off, out, prefix + f.spelling + ".")


def count_fields(decl):
    """Second way: every named FIELD_DECL below the declaration (anonymous containers excluded)."""
    return len({k.hash for k in decl.walk_preorder() if k.kind == ci.CursorKind.FIELD_DECL and not unnamed(k)})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("src")
    ap.add_argument("repo")
    ap.add_argument("--at-tag", action="append", default=[])
    ap.add_argument("--out")
    a = ap.parse_args()
    sj = json.load(open(os.path.join(a.repo, "catalog/udf/sources.json")))
    tags = {s["name"]: s["tag"] for s in sj["sources"] if "tag" in s}
    for kv in a.at_tag:
        k, v = kv.split("=", 1)
        tags[k] = v
    outp = a.out or os.path.join(a.repo, ".corpus-work/udf/lists/on-disk/struct-fields.tsv")
    os.makedirs(os.path.dirname(outp), exist_ok=True)
    idx = ci.Index.create()
    rows, errs, nstruct = [], [], 0
    for src, rel, filt in TARGETS:
        tag = tags.get(src)
        root = os.path.join(a.src, src)
        d = os.path.join(root, tag) if tag and os.path.isdir(os.path.join(root, tag)) else None
        if d is None:
            subs = sorted(glob.glob(os.path.join(root, "*")))
            if len(subs) == 1:
                d = subs[0]
        if d is None or not os.path.isfile(os.path.join(d, rel)):
            sys.exit("missing input: %s/%s/%s" % (src, tag, rel))
        path = os.path.join(d, rel)
        args = ["-x", "c", "-std=gnu11", "--target=x86_64-linux-gnu", "-I", STUB, "-I", os.path.dirname(path),
                "-D__packed=__attribute__((packed))", "-D__KERNEL__", "-include", os.path.join(STUB, "stdint.h")]
        tu = idx.parse(path, args=args)
        bad = [x for x in tu.diagnostics if x.severity >= 3]
        if bad:
            sys.exit("parse errors in %s: %s" % (path, bad[0]))
        base = os.path.basename(path)
        seen = set()
        for c in tu.cursor.get_children():
            if not c.location.file or os.path.basename(c.location.file.name) != base:
                continue
            anon = lambda x: x.spelling == "" or x.is_anonymous() or x.spelling.startswith("(")
            if c.kind == ci.CursorKind.TYPEDEF_DECL:
                rt = c.underlying_typedef_type.get_canonical()
                decl = rt.get_declaration()
                if decl.kind != ci.CursorKind.STRUCT_DECL:
                    continue
                tname = c.spelling if anon(decl) else decl.spelling
                alias = c.spelling
            elif c.kind == ci.CursorKind.STRUCT_DECL and c.is_definition() and c.spelling:
                rt = c.type.get_canonical()
                decl = c
                tname = c.spelling
                alias = ""
            else:
                continue
            if decl.hash in seen:
                continue
            seen.add(decl.hash)
            if filt is not None and tname not in filt and alias not in filt:
                continue
            if not decl.is_definition():
                continue
            if src == "linux" and tname.startswith("kernel_"):
                continue  # in-memory host-order twins, not on disk
            fl = []
            walk(rt, 0, fl)
            nstruct += 1
            size = rt.get_size()
            names = [x[0] for x in fl]
            direct = count_fields(decl)
            anon_extra = 0
            has_union = any(k.kind == ci.CursorKind.UNION_DECL for k in decl.get_children())
            group = "%s:%s" % (src, tname)
            fixed_sum = prev_end = gap = 0
            for (fname, off, t, f) in fl:
                tc = t.get_canonical()
                var = tc.kind == ci.TypeKind.INCOMPLETEARRAY or (
                    tc.kind == ci.TypeKind.CONSTANTARRAY and tc.element_count == 0)
                fsz = 0 if var else t.get_size()
                if fsz < 0:
                    errs.append("%s.%s: size %d" % (group, fname, fsz))
                    fsz = 0
                if f.is_bitfield():
                    errs.append("%s.%s: bitfield not handled" % (group, fname))
                if var:
                    note = tail_note(fname, [n for n in names if n != fname])
                    ssz = "var"
                else:
                    note = ""
                    ssz = str(fsz)
                    if off > prev_end:
                        gap += off - prev_end
                    prev_end = max(prev_end, off + fsz)
                    fixed_sum += fsz
                loc = "%s:%s:%d %s.%s" % (src, rel, f.location.line, tname, fname)
                rows.append(["field|%s|%s" % (group, fname), src, tag or "", tname, alias, fname, str(off), ssz,
                             t.spelling, str(size), note, loc])
            if len(fl) != direct + anon_extra:
                errs.append("%s: field count %d != %d+%d" % (group, len(fl), direct, anon_extra))
            if not has_union and fixed_sum + gap + max(0, size - prev_end) != size:
                errs.append("%s: sum %d+gap %d != size %d" % (group, fixed_sum, gap, size))
            if gap:
                errs.append("%s: %d padding bytes (not packed?)" % (group, gap))
    keys = [r[0] for r in rows]
    if len(keys) != len(set(keys)):
        errs.append("duplicate keys")
    hdr = ["item", "group", "value", "key", "ref", "how", "notes"]
    rows2 = []
    for r in rows:
        k, source, tg, struct, alias, field, off, sz, ct, ssz_, tail, loc = r
        _, grp, val = k.split("|", 2)
        ref, _, ptr = loc.partition(" ")
        notes = "offset %s; size %s; c_type %s; struct_size %s; struct %s%s; tag %s" % (
            off, sz, ct, ssz_, struct, ("; typedef " + alias) if alias else "", tg)
        if tail:
            notes += "; tail: " + tail
        rows2.append(["field", grp, val, k, ref, "libclang", notes + "; " + ptr])
    rows = rows2
    with open(outp, "w", newline="\n") as fh:
        fh.write("\t".join(hdr) + "\n")
        for r in rows:
            fh.write("\t".join(r) + "\n")
    print("structs=%d rows=%d errors=%d out=%s" % (nstruct, len(rows), len(errs), outp))
    if errs:
        open(os.path.join(os.path.dirname(HERE), "tmp", "errors.txt"), "w").write("\n".join(errs))
        print("\n".join(errs[:15]))
        sys.exit(1)


if __name__ == "__main__":
    main()
