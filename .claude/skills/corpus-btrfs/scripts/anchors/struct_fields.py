#!/usr/bin/env python3
"""Anchor list: fields of the on-disk structs of btrfs (linux fs/btrfs + uapi btrfs_tree.h, btrfs-progs).

TSV columns: item group value key ref how notes (key = item|group|value). One row per leaf field; value is
OFFSET:SIZE in bytes from the outermost struct; nested and union members get dotted paths; an array is one row
(element count in notes); a flexible array has SIZE 0. Groups of progs rows start with "btrfs-progs:" (only
structs the linux set does not define). Out: ioctl structs, send stream, btrfs-image metadump, CPU-endian keys.

Method: the text of every packed struct/union (brace matched) and every one-line #define is put into one
synthetic translation unit which libclang lays out; no kernel headers needed. Files are read from the tag with
`git archive` with lazy fetch off.

Run (Git Bash):
    ~/.venvs/corpus/Scripts/python.exe -I struct_fields.py --out struct-fields.tsv \
        [--at-tag linux=v2.6.29,btrfs-progs=v0.2] [--self-check self-check.txt]
Needs: Python 3 with libclang, git, clones under --src-root (default $CORPUS_SRC or ~/.cache/corpus-src).
Exit 0 ok, 2 on any failure. Self-check: a second text count of packed structs, the super block static_assert
(4096), and every BTRFS_SETGET(_STACK)_FUNCS member width in the sources against the extracted size.
"""
import argparse, io, os, re, subprocess, sys, tarfile

DEFAULT = {"linux": "v7.3", "btrfs-progs": "v7.3"}
# struct -> first linux tag (checked) that must define it
REQUIRED_FROM = {n: "v2.6.29" for n in (
    "btrfs_super_block", "btrfs_header", "btrfs_item", "btrfs_leaf", "btrfs_node", "btrfs_key_ptr", "btrfs_disk_key",
    "btrfs_inode_item", "btrfs_root_item", "btrfs_dev_item", "btrfs_chunk", "btrfs_stripe", "btrfs_dir_item",
    "btrfs_file_extent_item", "btrfs_extent_item", "btrfs_dev_extent", "btrfs_block_group_item", "btrfs_inode_ref")}
REQUIRED_FROM.update({"btrfs_free_space_header": "v3.0", "btrfs_free_space_entry": "v3.0",
                      "btrfs_verity_descriptor_item": "v5.15", "btrfs_stripe_extent": "v6.7"})
LINUX_PATHS = ["include/uapi/linux/btrfs_tree.h", "include/uapi/linux/btrfs.h", "fs/btrfs"]
PROGS_PATHS = ["kernel-shared", "kernel-lib", "common", "mkfs", "check", "convert", "image", "tune", "cmds",
               "ctree.h", "disk-io.h", "volumes.h", "transaction.h", "ioctl.h", "hash.h"]
# not on-disk btrfs filesystem structures
SKIP_FILE = re.compile(r"(^|/)(send[^/]*|ioctl\.[ch]|uapi/btrfs\.h|linux/btrfs\.h|metadump[^/]*|sanitize[^/]*|tests)(/|$)")
PRELUDE = """typedef unsigned char __u8, u8, uint8_t; typedef unsigned short __u16, u16, __le16, __be16, uint16_t;
typedef unsigned int __u32, u32, __le32, __be32, uint32_t; typedef unsigned long long __u64, u64, __le64, __be64, uint64_t;
#define __packed __attribute__((packed))
#define __DECLARE_FLEX_ARRAY(T, n) T n[0]
#define DECLARE_FLEX_ARRAY(T, n) T n[0]
#define __counted_by(x)
#define __counted_by_le(x)
#define __bitwise
#define __nonstring
"""
HEAD = re.compile(r"^[ \t]*(?:typedef\s+)?(struct|union)\s+(?:(?:__packed|__attribute__\s*\(\(\s*__packed__\s*\)\))\s+)?(\w+)\s*\{", re.M)
PACK = re.compile(r"__packed\b|__packed__")
LE = re.compile(r"\b__(le|be)(16|32|64)\b")


class Fail(Exception):
    pass


def vkey(t):
    return ([int(x) for x in re.findall(r"\d+", t)] + [0, 0, 0, 0])[:4]


def find_repo(root, name, tag):
    base = os.path.join(root, name)
    for d in [tag] + (sorted(os.listdir(base)) if os.path.isdir(base) else []):
        g = os.path.join(base, d)
        if os.path.exists(os.path.join(g, ".git")) and git(g, "rev-parse", "-q", "--verify", tag + "^{commit}").returncode == 0:
            return g
    raise Fail("no git checkout of %s under %s has tag %s" % (name, root, tag))


def git(repo, *args):
    return subprocess.run(["git", "-C", repo] + list(args), capture_output=True,
                          env=dict(os.environ, GIT_NO_LAZY_FETCH="1"))


def read_tag(repo, tag, paths):
    r = git(repo, "ls-tree", "--name-only", tag, "--", *paths)
    if r.returncode:
        raise Fail("ls-tree %s failed: %s" % (tag, r.stderr[:200]))
    have = r.stdout.decode().split()
    if not have:
        raise Fail("none of the paths exist at %s" % tag)
    r = git(repo, "archive", tag, "--", *have)
    if r.returncode:
        raise Fail("git archive %s failed: %s" % (tag, r.stderr[:300]))
    out = {}
    with tarfile.open(fileobj=io.BytesIO(r.stdout)) as t:
        for m in t.getmembers():
            if m.isfile() and m.name.endswith((".h", ".c")):
                out[m.name] = t.extractfile(m).read().decode("utf-8", "replace")
    return out


def blank_comments(s):
    return re.sub(r"/\*.*?\*/|//[^\n]*", lambda m: re.sub(r"[^\n]", " ", m.group()), s, flags=re.S)


def definitions(text):
    """(name, kind, start line, body text, packed) for every named struct/union definition."""
    for m in HEAD.finditer(text):
        i, depth = m.end(), 1
        while depth and i < len(text):
            depth += {"{": 1, "}": -1}.get(text[i], 0)
            i += 1
        end = text.find(";", i)
        if depth or end < 0:
            raise Fail("unterminated definition of %s" % m.group(2))
        packed = bool(PACK.search(text[i:end]) or PACK.search(m.group()))
        line = text.count("\n", 0, m.start(1)) + 1
        yield m.group(2), m.group(1), line, text[m.start(1):i], packed


def collect(files):
    """Packed, disk-typed definitions of a source set, and notes on what was left out."""
    structs, left, defines, npacked = {}, [], [], 0
    enums = []
    order = sorted(files, key=lambda f: (not f.endswith("btrfs_tree.h"), not f.endswith("ctree.h"), f.endswith(".c"), f))
    for f in order:
        text = blank_comments(files[f])
        for m in re.finditer(r"^#[ \t]*define[ \t]+([A-Z_][A-Z0-9_]*)[ \t]+([^\n\\]+)$", text, re.M):
            defines.append((m.group(1), m.group(2).strip()))
        if f.endswith(("btrfs.h", "btrfs_tree.h")):
            enums += re.findall(r"^enum\b[^{;()]*\{[^{}]*\}", text, re.M)
        if SKIP_FILE.search(f):
            continue
        # second count: packed closers in the file
        npacked += len(re.findall(r"\}\s*(?:__packed|__attribute__\s*\(\(\s*__packed__\s*\)\))", text))
        for name, kind, line, body, packed in definitions(text):
            if not packed:
                if LE.search(body):
                    left.append("unpacked with __le/__be members: %s (%s:%d)" % (name, f, line))
                continue
            if name == "btrfs_key" or re.search(r"^\s*(?:(?:const|struct|union)\s+)*\w+\s*\*+\s*\w+[^;=()]*;", body, re.M):
                left.append("packed but CPU-typed or with pointers (in memory): %s (%s:%d)" % (name, f, line))
                continue
            structs.setdefault(name, {"name": name, "kind": kind, "file": f, "line": line, "body": body})
    return structs, left, defines + [(None, e) for e in dict.fromkeys(enums)], npacked


def layout(structs, defines):
    import clang.cindex as ci
    src, seen = [PRELUDE], set()
    for n, v in defines:
        if n is None:
            src.append(v + ";\n")
        elif n not in seen:
            seen.add(n)
            src.append("#define %s %s\n" % (n, v))
    pending, done, order = dict(structs), set(), []
    while pending:
        ready = [n for n, s in pending.items()
                 if all(d in done or d == n or d not in structs
                        for d in re.findall(r"\b(?:struct|union)\s+(\w+)\s+\w", s["body"]))]
        if not ready:
            raise Fail("dependency cycle: %s" % sorted(pending))
        for n in ready:
            order.append(n)
            done.add(n)
            del pending[n]
    where = {}
    for n in order:
        start = "".join(src).count("\n") + 1
        src.append(structs[n]["body"] + " __attribute__((packed));\n")
        where[n] = (start, "".join(src).count("\n"))
    code = "".join(src)
    tu = ci.Index.create().parse("syn.c", args=["-x", "c", "-std=gnu11", "-target", "x86_64-pc-linux-gnu", "-w", "-nostdinc"],
                                 unsaved_files=[("syn.c", code)])
    errs = [d for d in tu.diagnostics if d.severity >= 3]
    if errs:
        raise Fail("synthetic unit does not parse: %s" % ["%d: %s" % (d.location.line, d.spelling) for d in errs[:5]])
    K, out = ci.TypeKind, {}

    def flatten(t, base, prefix, top, acc, line):
        anon = 0
        for f in t.get_fields():
            off, ft = f.get_field_offsetof(), f.type
            canon, name = ft.get_canonical(), f.spelling
            if not name or "unnamed" in name or "anonymous" in name:
                anon += 1
                name = "_anon%d" % anon
            path = prefix + "." + name
            if off < 0:
                raise Fail("no offset for %s" % path)
            src_line = line if line is not None else structs[top]["line"] + f.location.line - where[top][0]
            if canon.kind == K.RECORD:
                flatten(canon, base + off, path, top, acc, src_line)
                continue
            size, note = ft.get_size(), []
            if f.is_bitfield():
                w, bit = f.get_bitfield_width(), (base + off) % 8
                note.append("bit-field %d bits at bit %d" % (w, bit))
                size = (bit + w + 7) // 8
            if canon.kind == K.INCOMPLETEARRAY or (canon.kind == K.CONSTANTARRAY and canon.element_count == 0):
                size = 0
                note.append("flexible array of %s" % canon.element_type.spelling)
            elif canon.kind == K.CONSTANTARRAY:
                note.append("array of %d x %d bytes (%s)" % (canon.element_count, canon.element_type.get_size(),
                                                              canon.element_type.spelling))
            if size < 0:
                raise Fail("no size for %s" % path)
            acc.append({"path": path, "off": (base + off) // 8, "size": size, "line": src_line, "note": "; ".join(note)})

    for c in tu.cursor.get_children():
        if c.kind in (ci.CursorKind.STRUCT_DECL, ci.CursorKind.UNION_DECL) and c.is_definition() and c.spelling in structs:
            acc = []
            flatten(c.type, 0, c.spelling, c.spelling, acc, None)
            out[c.spelling] = {"size": c.type.get_size(), "fields": acc}
    if set(out) != set(structs):
        raise Fail("not laid out: %s" % sorted(set(structs) - set(out)))
    return out


def width_checks(files, lay):
    """Every accessor macro names struct, member and width; compare with the extracted leaf size."""
    n, bad = 0, []
    pat = re.compile(r"BTRFS_SETGET(?:_STACK|_HEADER)?_FUNCS\(\s*\w+\s*,\s*(?:struct\s+)?(\w+)\s*,\s*([\w.]+)\s*,\s*(\d+)\s*\)")
    for f, t in files.items():
        for s, m, bits in pat.findall(blank_comments(t)):
            if s not in lay:
                continue
            leaf = {x["path"]: x["size"] for x in lay[s]["fields"]}
            key = s + "." + m
            n += 1
            if leaf.get(key) != int(bits) // 8:
                bad.append("%s: accessor %s bits, extracted %s (%s)" % (key, bits, leaf.get(key), f))
    return n, bad


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src-root", default=os.environ.get("CORPUS_SRC") or os.path.expanduser("~/.cache/corpus-src"))
    ap.add_argument("--out", required=True)
    ap.add_argument("--self-check")
    ap.add_argument("--at-tag", default="")
    a = ap.parse_args()
    tags = dict(DEFAULT)
    for part in filter(None, a.at_tag.split(",")):
        n, _, t = part.partition("=")
        if n not in tags:
            raise Fail("unknown source %s" % n)
        tags[n] = t
    rows, chk, sets = [], [], {}
    for src, paths in (("linux", LINUX_PATHS), ("btrfs-progs", PROGS_PATHS)):
        tag = tags[src]
        files = read_tag(find_repo(a.src_root, src, tag), tag, paths)
        structs, left, defines, npacked = collect(files)
        if not structs:
            raise Fail("no packed structs in %s %s" % (src, tag))
        lay = layout(structs, defines)
        sets[src] = (structs, lay, files, left, npacked)
    ls, ll = sets["linux"][0], sets["linux"][1]
    for name, since in REQUIRED_FROM.items():
        if name not in ls:
            if vkey(tags["linux"]) >= vkey(since):
                raise Fail("expected struct %s not found at linux %s" % (name, tags["linux"]))
            rows.append([name, "absent", "not present at %s" % tags["linux"], "linux:%s@%s" % (name, tags["linux"]),
                         "absent", "required from %s" % since])

    def emit(group, name, src):
        s, l = sets[src][0][name], sets[src][1][name]
        for fd in l["fields"]:
            ref = "%s:%s:%d" % (src, s["file"], fd["line"])
            if tags[src] != DEFAULT[src]:
                ref += "@" + tags[src]
            rows.append([fd["path"], group, "%d:%d" % (fd["off"], fd["size"]), ref, "parsed", fd["note"]])
    for name in sorted(ls):
        emit(name, name, "linux")
    ps, pl = sets["btrfs-progs"][0], sets["btrfs-progs"][1]
    only = sorted(set(ps) - set(ls))
    for name in only:
        emit("btrfs-progs:" + name, name, "btrfs-progs")

    bad = []
    for src, (structs, lay, files, left, npacked) in sets.items():
        n, b = width_checks(files, lay)
        bad += b
        chk.append("%s %s: packed structs extracted %d; text count of packed closers %d; left out %d; accessor widths checked %d, disagreements %d"
                   % (src, tags[src], len(structs), npacked, len(left), n, len(b)))
        chk += ["  left out: " + x for x in left]
    if "btrfs_super_block" in ll:
        sz = ll["btrfs_super_block"]["size"]
        chk.append("static_assert sizeof(btrfs_super_block) == 4096: extracted %d" % sz)
        if sz != 4096 and any("sizeof(struct btrfs_super_block) ==" in t for t in sets["linux"][2].values()):
            bad.append("super block size %d" % sz)
    for name in sorted(set(ps) & set(ls)):
        sig = lambda x: [(f["path"], f["off"], f["size"]) for f in x[name]["fields"]]
        if sig(ll) != sig(pl):
            chk.append("progs layout differs from linux: %s" % name)
    chk.append("progs-only structs: %s" % (", ".join(only) or "none"))
    chk.append("sizes: " + ", ".join("%s=%d" % (n, ll[n]["size"]) for n in sorted(ll)))
    chk += ["DISAGREE " + x for x in bad]
    if a.self_check:
        with open(a.self_check, "w", encoding="utf-8", newline="\n") as fh:
            fh.write("\n".join(chk) + "\n")
    with open(a.out, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("item\tgroup\tvalue\tkey\tref\thow\tnotes\n")
        for item, group, value, ref, how, notes in rows:
            fh.write("\t".join((item, group, value, "%s|%s|%s" % (item, group, value), ref, how, notes)) + "\n")
    if bad:
        raise Fail("%d disagreements (see self-check)" % len(bad))
    print("struct_fields: %d rows, %d linux structs, %d progs-only" % (len(rows), len(ls), len(only)))


if __name__ == "__main__":
    try:
        main()
    except Fail as e:
        sys.stderr.write("struct_fields: FAIL: %s\n" % e)
        sys.exit(2)
