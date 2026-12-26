#!/usr/bin/env python3
"""Anchor list: fields of the jbd2 on-disk structs and the jbd2 on-disk constants.

Sources: linux include/linux/jbd2.h and e2fsprogs lib/ext2fs/kernel-jbd.h (the e2fsprogs
copy of the same structs; e2fsck/jfs_user.h defines no on-disk items and is checked for that).

Run (needs the venv with libclang, https://pypi.org/project/libclang/):
    ~/.venvs/corpus/Scripts/python .claude/skills/corpus-ext4/scripts/anchors/struct_fields_jbd2.py \
        [--src-root DIR] [--linux-tag v7.3] [--e2fsprogs-tag v1.47.4] [--at-tag TAG | NAME=TAG,NAME=TAG] \
        --out struct-fields-jbd2.tsv
--src-root defaults to $CORPUS_SRC, else ~/.cache/corpus-src. --at-tag reruns at another release (a bare TAG
applies to each source that has it; NAME is linux or e2fsprogs); refs then carry @TAG. An input declared in
REQUIRED_FROM and missing before its tag gives one "not present at <tag>" row; from its tag on, or when not
declared, a missing input exits non-zero. Columns: item group value key ref how notes (key = item|group|value,
unique; groups of e2fsprogs rows start with "e2fsprogs:"). Struct field value is OFFSET:SIZE in bytes; fields of the
block tags whose presence depends on journal features say so in notes. A file is read from
<src-root>/<name>/<tag>/<path>; if absent there, from `git show <tag>:<path>` in any git
checkout under <src-root>/<name>/.

Method: the on-disk region of each header is cut out by text (from JBD2_MAGIC_NUMBER to an
end marker), then parsed by libclang (structs: AST layout; constants: preprocessing record).
Self-checks (all must pass, else exit 1): (1) per prefix, the count of `#define` lines in
the whole header equals the count of rows; (2) every field row of the field tables in
Documentation/filesystems/ext4/journal.rst (before "Fast commits") has a parsed field at
the same offset and name, every parsed field is in the tables, and the superblock and
header sizes match the document. Documented differences are listed in DOC_EXCEPTIONS.
(3) for every row, the line named in `ref` (a line of the file at the tag) contains the item's
name. Exit non-zero on any missing file, struct, constant, parse error, timeout (60 s per file,
600 s total) or self-check mismatch.
"""
import argparse
import os
import re
import subprocess
import sys
import threading
import time

PER_FILE_S = 60
TOTAL_S = 600
T0 = time.time()

PRELUDE = """typedef unsigned char __u8;
typedef unsigned short __u16;
typedef unsigned short __be16;
typedef unsigned int __u32;
typedef unsigned int u32;
typedef unsigned int __be32;
typedef int __s32;
typedef unsigned long long __u64;
typedef unsigned long long __be64;
"""

# JFS_ is the macro prefix of e2fsprogs kernel-jbd.h before v1.44 (the kernel jbd2.h uses JBD2_ throughout; the
# e2fsprogs copy at those releases mixes JFS_ and JBD2_ names), so both are read.
PFX = r"(?:JBD2|JFS)"
SOURCES = [
    dict(name="linux", tag_arg="linux_tag", path="include/linux/jbd2.h", group_prefix="",
         end=r"^#ifdef __KERNEL__"),
    dict(name="e2fsprogs", tag_arg="e2fsprogs_tag", path="lib/ext2fs/kernel-jbd.h",
         group_prefix="e2fsprogs:", end=r"^#define " + PFX + r"_KNOWN_COMPAT_FEATURES"),
]
DOC_PATH = "Documentation/filesystems/ext4/journal.rst"
NO_ONDISK_PATH = ("e2fsprogs", "e2fsck/jfs_user.h")

EXPECTED_STRUCTS = ["journal_header_t", "journal_block_tag3_t", "journal_block_tag_t",
                    "jbd2_journal_block_tail", "jbd2_journal_revoke_header_t",
                    "commit_header", "journal_superblock_t"]
# Items that did not exist yet at the oldest supported releases, with the release from which each exists (checked with git
# against the tags of both repositories): before it the item gets one "not present at <tag>" row; from it on, a failure.
REQUIRED_FROM = {
    ("linux", "journal_block_tag3_t"): "v3.17", ("linux", "jbd2_journal_block_tail"): "v3.5",
    ("linux", "JBD2_CRC32C_CHKSUM"): "v3.5", ("linux", "JBD2_FEATURE_INCOMPAT_CSUM_V2"): "v3.5",
    ("linux", "JBD2_FEATURE_INCOMPAT_CSUM_V3"): "v3.17", ("linux", "JBD2_FEATURE_INCOMPAT_FAST_COMMIT"): "v5.10",
    ("e2fsprogs", "journal_block_tag3_t"): "v1.43", ("e2fsprogs", "jbd2_journal_block_tail"): "v1.43",
    ("e2fsprogs", "JBD2_CRC32C_CHKSUM"): "v1.43", ("e2fsprogs", "JBD2_FEATURE_INCOMPAT_CSUM_V2"): "v1.43",
    ("e2fsprogs", "JBD2_FEATURE_INCOMPAT_CSUM_V3"): "v1.43", ("e2fsprogs", "JBD2_FEATURE_INCOMPAT_FAST_COMMIT"): "v1.46.0",
    ("linux", "Documentation/filesystems/ext4/journal.rst"): "v4.20",
}
# Feature-dependent block tag fields (include/linux/jbd2.h comment above journal_block_tag3_s; journal_tag_bytes in fs/jbd2/journal.c)
TAG_NOTES = {
    "journal_block_tag_t": "tag used without INCOMPAT_CSUM_V3; its length is journal_tag_bytes(): 12, +2 with CSUM_V2, -4 without INCOMPAT_64BIT",
    "journal_block_tag3_t": "tag used with INCOMPAT_CSUM_V3; its length is always 16 (journal_tag_bytes())",
}
TAG_FIELD_NOTES = {
    "journal_block_tag_t.t_blocknr_high": "present only with INCOMPAT_64BIT (the tag is 4 bytes shorter without it)",
    "journal_block_tag3_t.t_blocknr_high": "meaningful only with INCOMPAT_64BIT",
}
# struct names of the e2fsprogs copy before v1.44 (without the jbd2_ prefix)
STRUCT_ALIAS = {"jbd2_journal_revoke_header_t": "journal_revoke_header_t",
                "jbd2_journal_block_tail": "journal_block_tail"}
# parsed fields the documentation of an older release does not list yet: (source, struct, name) -> reason.
# Applies only where the document has no row for the field; a row that exists is still compared.
DOC_MISSING_OK = {
    ("linux", "commit_header", "h_commit_nsec"): "documentation of v5.x lists no row for h_commit_nsec (0x38)",
    ("e2fsprogs", "commit_header", "h_commit_nsec"): "documentation of v5.x lists no row for h_commit_nsec (0x38)",
}
EXPECTED_MACROS = ["JBD2_MAGIC_NUMBER", "JBD2_DESCRIPTOR_BLOCK", "JBD2_COMMIT_BLOCK",
                   "JBD2_REVOKE_BLOCK", "JBD2_SUPERBLOCK_V1", "JBD2_SUPERBLOCK_V2",
                   "JBD2_CRC32_CHKSUM", "JBD2_MD5_CHKSUM", "JBD2_SHA1_CHKSUM",
                   "JBD2_CRC32C_CHKSUM", "JBD2_FLAG_ESCAPE", "JBD2_FLAG_SAME_UUID",
                   "JBD2_FLAG_DELETED", "JBD2_FLAG_LAST_TAG", "JBD2_FEATURE_COMPAT_CHECKSUM",
                   "JBD2_FEATURE_INCOMPAT_REVOKE", "JBD2_FEATURE_INCOMPAT_64BIT",
                   "JBD2_FEATURE_INCOMPAT_ASYNC_COMMIT", "JBD2_FEATURE_INCOMPAT_CSUM_V2",
                   "JBD2_FEATURE_INCOMPAT_CSUM_V3", "JBD2_FEATURE_INCOMPAT_FAST_COMMIT"]

# Object-like macros of the on-disk region that are not anchor items (masks, helpers).
IGNORED_MACROS = re.compile(r"^(_LINUX_JBD2?_H|JBD2_KNOWN_(COMPAT|ROCOMPAT|INCOMPAT)_FEATURES|"
                            r"JBD2_MIN_JOURNAL_BLOCKS|JBD2_MAX_JOURNAL_BLOCKS|"
                            r"JBD2_DEFAULT_FAST_COMMIT_BLOCKS|JFS_KNOWN_(COMPAT|ROCOMPAT|INCOMPAT)_FEATURES|"
                            r"JBD2?_TAG_SIZE(32|64))$")

# (macro-name regex, group, how the value is described)
MACRO_GROUPS = [
    (PFX + r"_MAGIC_NUMBER", "magic"),
    (PFX + r"_[A-Z0-9]+_BLOCK", "block-type"),
    (PFX + r"_SUPERBLOCK_V[0-9]+", "superblock-version"),
    (PFX + r"_[A-Z0-9]+_CHKSUM", "chksum-type"),
    (PFX + r"_CRC32_CHKSUM_SIZE", "chksum-size"),
    (PFX + r"_CHECKSUM_BYTES", "chksum-size"),
    (PFX + r"_FLAG_[A-Z0-9_]+", "tag-flag"),
    (PFX + r"_FEATURE_COMPAT_[A-Z0-9_]+", "feature-compat"),
    (PFX + r"_FEATURE_RO_COMPAT_[A-Z0-9_]+", "feature-ro-compat"),
    (PFX + r"_FEATURE_INCOMPAT_[A-Z0-9_]+", "feature-incompat"),
    (r"UUID_SIZE|" + PFX + r"_USERS_MAX|" + PFX + r"_USERS_SIZE", "superblock-size"),
]
# self-check 1: (group, regex of the `#define` line that a plain count uses)
COUNT_CHECKS = [
    ("magic", PFX + r"_MAGIC_NUMBER"),
    ("block-type", PFX + r"_[A-Z0-9]+_BLOCK"),
    ("superblock-version", PFX + r"_SUPERBLOCK_V[0-9]+"),
    ("chksum-type", PFX + r"_[A-Z0-9]+_CHKSUM"),
    ("chksum-size", PFX + r"_CRC32_CHKSUM_SIZE|" + PFX + r"_CHECKSUM_BYTES"),
    ("tag-flag", PFX + r"_FLAG_[A-Z0-9_]+"),
    ("feature-compat", PFX + r"_FEATURE_COMPAT_[A-Z0-9_]+"),
    ("feature-ro-compat", PFX + r"_FEATURE_RO_COMPAT_[A-Z0-9_]+"),
    ("feature-incompat", PFX + r"_FEATURE_INCOMPAT_[A-Z0-9_]+"),
    ("superblock-size", r"UUID_SIZE|" + PFX + r"_USERS_MAX|" + PFX + r"_USERS_SIZE"),
]

# Documented differences between the format document and a source: (source, struct, name) -> reason.
DOC_EXCEPTIONS = {
    ("linux", "jbd2_journal_revoke_header_t", "blocks"):
        "document row for the block-number array that follows the fixed header",
    ("e2fsprogs", "journal_superblock_t", "s_head"):
        "e2fsprogs declares offset 0x58 inside s_padding[41]",
    ("e2fsprogs", "journal_superblock_t", "s_padding"):
        "e2fsprogs s_padding[41] starts at 0x58 (document: s_head at 0x58, s_padding[40] at 0x5C)",
    ("e2fsprogs", "jbd2_journal_revoke_header_t", "blocks"):
        "document row for the block-number array that follows the fixed header",
}
DOC_NAME_ALIAS = {"s_num_fc_blocks": "s_num_fc_blks"}
DOC_STRUCT_ALIAS = {"jbd2_journal_revoke_header_s": "jbd2_journal_revoke_header_t",
                    "journal_revoke_header_s": "jbd2_journal_revoke_header_t"}
DOC_ONLY_STRUCTS = {"jbd2_journal_revoke_tail": "document names the revoke-block tail; the headers have no separate struct for it"}


def die(msg):
    print("ERROR: " + msg, file=sys.stderr)
    sys.exit(1)


class Missing(Exception):
    pass


class Fail(Exception):
    pass


def read_source_opt(root, name, tag, path):
    """read_source, but None when the file does not exist at the tag."""
    try:
        return read_source(root, name, tag, path, missing=True)
    except Missing:
        return None


def read_source(root, name, tag, path, missing=False):
    """Return file text from <root>/<name>/<tag>/<path>, else `git show <tag>:<path>`."""
    p = os.path.join(root, name, tag, *path.split("/"))
    if os.path.isfile(p):
        with open(p, encoding="utf-8", newline="") as f:
            return f.read().replace("\r\n", "\n")
    g = find_checkout(root, name, tag)
    if g is None:
        die("%s:%s at %s: no tree, and no git checkout of %s under %s has the tag" % (name, path, tag, name, root))
    r = subprocess.run(["git", "-C", g, "show", "%s:%s" % (tag, path)], capture_output=True)
    if r.returncode == 0:
        return r.stdout.decode("utf-8").replace(chr(13) + chr(10), chr(10))
    err = r.stderr.decode("utf-8", "replace").strip()
    if not ("does not exist in" in err or "exists on disk, but not in" in err):
        die("git show %s:%s failed in %s: %s" % (tag, path, g, err))
    if missing:
        raise Missing(path)
    die("%s:%s is not at %s (tree and git checkout %s)" % (name, path, tag, g))


def timed(fn, what):
    """Run fn in a thread with the per-file and total limits; exit non-zero on timeout."""
    left = TOTAL_S - (time.time() - T0)
    if left <= 0:
        die("total time limit of %d s used up before %s" % (TOTAL_S, what))
    box = {}

    def run():
        try:
            box["v"] = fn()
        except BaseException as e:  # noqa
            box["e"] = e
    t = threading.Thread(target=run, daemon=True)
    t.start()
    t.join(min(PER_FILE_S, left))
    if t.is_alive():
        print("ERROR: timeout parsing %s" % what, file=sys.stderr)
        os._exit(1)
    if "e" in box:
        raise box["e"]
    return box["v"]


def cut_region(text, end_re, what):
    lines = text.split("\n")
    start = None
    for i, l in enumerate(lines):
        if start is None and re.match(r"#define\s+" + PFX + r"_MAGIC_NUMBER\b", l):
            start = i
        elif start is not None and re.match(end_re, l):
            return start + 1, "\n".join(lines[start:i]) + "\n"
    die("%s: on-disk region markers not found (start JBD2_MAGIC_NUMBER or JFS_MAGIC_NUMBER, end /%s/)" % (what, end_re))


def eval_expr(expr, known, what):
    e = re.sub(r"sizeof\s*\(\s*(__u32|u32)\s*\)", "4", expr)
    for _ in range(10):
        e2 = re.sub(r"\b[A-Za-z_][A-Za-z_0-9]*\b",
                    lambda m: str(known[m.group(0)]) if m.group(0) in known else m.group(0), e)
        if e2 == e:
            break
        e = e2
    e = re.sub(r"\b(0[xX][0-9a-fA-F]+|[0-9]+)[uUlL]*\b", lambda m: str(int(m.group(1), 0)), e)
    if not re.fullmatch(r"[0-9+\-*/() ]+", e):
        die("%s: cannot evaluate '%s'" % (what, expr))
    return int(eval(e.replace("/", "//"), {"__builtins__": {}}, {}))


def parse_region(ci, fname, line0, region, what):
    """Return (structs, macros). structs: list of dicts; macros: list of (name, valuetext, line)."""
    # libclang reports physical lines (it ignores #line), so shift them back to file lines.
    shift = line0 - 1 - PRELUDE.count("\n")
    src = PRELUDE + region
    idx = ci.Index.create()
    tu = idx.parse(fname, args=["--target=x86_64-linux-gnu", "-x", "c", "-std=gnu11"],
                   unsaved_files=[(fname, src)],
                   options=ci.TranslationUnit.PARSE_DETAILED_PROCESSING_RECORD)
    errs = [d for d in tu.diagnostics if d.severity >= ci.Diagnostic.Error]
    if errs:
        die("%s: parse errors: %s" % (what, "; ".join(str(d) for d in errs[:3])))
    typedef_of = {}
    structs = []
    macros = []
    for c in tu.cursor.get_children():
        if c.location.file is None or c.location.file.name != fname:
            continue
        if c.kind == ci.CursorKind.TYPEDEF_DECL:
            d = c.underlying_typedef_type.get_declaration()
            if d.kind == ci.CursorKind.STRUCT_DECL:
                typedef_of[d.hash] = c.spelling
        elif c.kind == ci.CursorKind.MACRO_DEFINITION:
            toks = [t for t in c.get_tokens() if t.kind != ci.TokenKind.COMMENT]
            if len(toks) > 1 and toks[1].spelling == "(" and \
                    toks[1].extent.start.column == toks[0].extent.end.column:
                continue  # function-like
            macros.append((c.spelling, " ".join(t.spelling for t in toks[1:]), c.location.line + shift))
    for c in tu.cursor.get_children():
        if c.location.file is None or c.location.file.name != fname:
            continue
        if c.kind == ci.CursorKind.STRUCT_DECL and c.is_definition():
            fields = []
            for f in c.get_children():
                if f.kind != ci.CursorKind.FIELD_DECL:
                    die("%s: struct %s has a non-field member (%s)" % (what, c.spelling, f.kind))
                if f.is_bitfield():
                    die("%s: bit-field %s.%s not handled" % (what, c.spelling, f.spelling))
                sz = f.type.get_size()
                off = f.get_field_offsetof()
                if sz < 0 or off < 0 or off % 8:
                    die("%s: no layout for %s.%s" % (what, c.spelling, f.spelling))
                fields.append(dict(name=f.spelling, off=off // 8, size=sz, type=f.type.spelling,
                                   line=f.location.line + shift))
            name = typedef_of.get(c.hash, c.spelling)
            if not name:
                die("%s: anonymous struct at line %d" % (what, c.location.line + shift))
            structs.append(dict(name=name, tag=c.spelling, size=c.type.get_size(), fields=fields,
                                line=c.location.line + shift))
    return structs, macros


def parse_doc(text):
    """Field tables before 'Fast commits': {struct tag: [(offset, name)]}, plus sizes."""
    lines = text.split("\n")
    # the tables stop at the "Fast commits" heading; a document from before fast commits (v5.10) has none
    stop = next((i for i, l in enumerate(lines) if l.strip() == "Fast commits"), None)
    if stop is not None:
        lines = lines[:stop]
    tables, cur_struct, i = [], None, 0
    while i < len(lines):
        l = lines[i]
        m = re.findall(r"``struct (\w+)``", l)
        if m and not l.startswith(" "):
            cur_struct = m[-1]
        if l.startswith(".. list-table::"):
            i += 1
            rows = []
            while i < len(lines) and (lines[i].startswith(" ") or lines[i] == ""):
                s = lines[i]
                if re.match(r"^   \* -( |$)", s):
                    rows.append([s[7:].strip()])
                elif re.match(r"^     -( |$)", s) and rows:
                    rows[-1].append(s[7:].strip())
                elif s.strip() and rows and not s.strip().startswith(":"):
                    rows[-1][-1] += " " + s.strip()
                i += 1
            if rows and rows[0][:3] == ["Offset", "Type", "Name"]:
                tables.append((cur_struct, rows[1:]))
            continue
        i += 1
    out = {}
    for st, rows in tables:
        for r in rows:
            if len(r) < 3 or not r[0] or not re.fullmatch(r"0x[0-9A-Fa-f]+", r[0]):
                continue
            name = re.sub(r"\[.*\]", "", r[2].replace(";", "").replace("\\_", "_")).strip()
            if "open coded" in name or not name:
                continue
            out.setdefault(st, []).append((int(r[0], 16), name))
    full = "\n".join(lines)
    m1 = re.search(r"common (\d+)-byte header\s+``struct journal_header_s``", full)
    m2 = re.search(r"``struct journal_superblock_s``,\s+which is (\d+) bytes long", full)
    if not m1 or not m2:
        die("document: header/superblock size statements not found")
    return out, {"journal_header_s": int(m1.group(1)), "journal_superblock_s": int(m2.group(1))}


def doc_check(src, structs, doc, sizes, problems):
    by_tag = {s["tag"]: s for s in structs}
    by_name = {s["name"]: s for s in structs}
    for new, old in STRUCT_ALIAS.items():   # e2fsprogs before v1.44 names these without the jbd2_ prefix
        if old in by_name and new not in by_name:
            by_name[new] = by_name[old]
            by_tag[new.replace("_t", "_s") if new.endswith("_t") else new] = by_name[old]
    matched = 0
    for tag, rows in doc.items():
        if tag is None:
            problems.append("document table before any struct mention")
            continue
        if tag in DOC_ONLY_STRUCTS:
            continue
        nm = DOC_STRUCT_ALIAS.get(tag)
        s = by_name.get(nm) if nm else by_tag.get(tag)
        if s is None and tag in by_name:
            s = by_name[tag]
        if s is None:
            problems.append("%s: document struct %s has no parsed struct" % (src, tag))
            continue
        pf = {f["name"]: f for f in s["fields"]}
        docnames = set()
        for off, name in rows:
            name = DOC_NAME_ALIAS.get(name, name)
            docnames.add(name)
            if (src, s["name"], name) in DOC_EXCEPTIONS:
                continue
            f = pf.get(name)
            if f is None or f["off"] != off:
                problems.append("%s: %s.%s at 0x%X in the document, parsed %s" %
                                (src, s["name"], name, off, "none" if f is None else "0x%X" % f["off"]))
            else:
                matched += 1
        for f in s["fields"]:
            if f["name"] in docnames or (src, s["name"], f["name"]) in DOC_EXCEPTIONS:
                continue
            if s["name"] == "commit_header" and f["off"] < 12:
                continue  # document: "(open coded)" common block header, 0x0-0xB
            if (src, s["name"], f["name"]) in DOC_MISSING_OK:
                continue
            problems.append("%s: parsed field %s.%s (0x%X) not in the document table" %
                            (src, s["name"], f["name"], f["off"]))
    for tag, n in sizes.items():
        s = by_tag.get(tag)
        if s is None or s["size"] != n:
            problems.append("%s: sizeof(%s) is %s, document says %d" %
                            (src, tag, "missing" if s is None else s["size"], n))
    return matched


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
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--src-root", default=os.environ.get("CORPUS_SRC") or
                    os.path.join(os.path.expanduser("~"), ".cache", "corpus-src"))
    ap.add_argument("--linux-tag", default=PINNED["linux"])
    ap.add_argument("--e2fsprogs-tag", default=PINNED["e2fsprogs"])
    ap.add_argument("--at-tag", help="TAG, or NAME=TAG[,NAME=TAG] (NAME linux or e2fsprogs): run at that release")
    ap.add_argument("--out", default=".corpus-work/ext4/lists/on-disk/struct-fields-jbd2.tsv")
    a = ap.parse_args()
    if not os.path.isdir(a.src_root):
        die("source root does not exist: %s" % a.src_root)
    try:
        import clang.cindex as ci
    except ImportError:
        die("libclang python package (clang.cindex) not importable; use the corpus venv")

    try:
        tags = tags_from_args(a)
    except Fail as e:
        die(str(e))
    a.linux_tag, a.e2fsprogs_tag = tags["linux"], tags["e2fsprogs"]
    rows, problems, log, absent = [], [], [], []
    parsed = {}
    for s in SOURCES:
        tag = getattr(a, s["tag_arg"])
        what = "%s:%s@%s" % (s["name"], s["path"], tag)
        text = read_source(a.src_root, s["name"], tag, s["path"])
        line0, region = cut_region(text, s["end"], what)
        structs, macros = timed(lambda: parse_region(ci, "region.h", line0, region, what), what)
        parsed[s["name"]] = (structs, macros, text)
        pre = s["group_prefix"]
        ref = lambda n, _s=s: "%s:%s:%d" % (_s["name"], _s["path"], n)
        names = {st["name"] for st in structs}
        for need in EXPECTED_STRUCTS:
            if need not in names and STRUCT_ALIAS.get(need) not in names:
                if (s["name"], need) in REQUIRED_FROM:
                    must_be_absent_ok(tag, REQUIRED_FROM[(s["name"], need)], "struct %s in %s" % (need, what))
                    absent.append(absent_row(tag, s["name"], s["path"] + "#" + need, pre + need, REQUIRED_FROM[(s["name"], need)]))
                    continue
                problems.append("%s: struct %s not found" % (what, need))
        for st in structs:
            for f in st["fields"]:
                note = "type %s; struct %s sizeof %d" % (f["type"], st["tag"], st["size"])
                if st["name"] in TAG_NOTES:
                    note += "; " + TAG_NOTES[st["name"]]
                    if st["name"] + "." + f["name"] in TAG_FIELD_NOTES:
                        note += "; " + TAG_FIELD_NOTES[st["name"] + "." + f["name"]]
                rows.append((st["name"] + "." + f["name"], pre + st["name"],
                             "%d:%d" % (f["off"], f["size"]), ref(f["line"]), "parsed", note))
        known, got = {}, {}
        for name, val, line in macros:
            grp = next((g for rx, g in MACRO_GROUPS if re.fullmatch(rx, name)), None)
            if grp is None:
                if not IGNORED_MACROS.match(name):
                    problems.append("%s: object-like macro %s (line %d) is neither an anchor nor ignored" %
                                    (what, name, line))
                continue
            m = re.fullmatch(r"(0[xX][0-9a-fA-F]+|[0-9]+)[uUlL]*", val)
            if m:
                v, note = m.group(1), ""
                known[name] = int(m.group(1), 0)
            else:
                n = eval_expr(val, known, "%s %s" % (what, name))
                known[name] = n
                v, note = str(n), "defined as %s" % val
            got[name] = grp
            rows.append((name, pre + grp, v, ref(line), "parsed", note))
        for need in EXPECTED_MACROS:
            if need not in got and re.sub(r"^JBD2_", "JFS_", need) not in got:
                if (s["name"], need) in REQUIRED_FROM:
                    must_be_absent_ok(tag, REQUIRED_FROM[(s["name"], need)], "constant %s in %s" % (need, what))
                    absent.append(absent_row(tag, s["name"], s["path"] + "#" + need, pre + "constant", REQUIRED_FROM[(s["name"], need)]))
                    continue
                problems.append("%s: constant %s not found" % (what, need))
        # self-check 1: plain count of #define lines
        for grp, rx in COUNT_CHECKS:
            # distinct names: a header may define one name twice (e2fsprogs v1.41/v1.42 JFS_FEATURE_INCOMPAT_REVOKE)
            plain = len(set(re.findall(r"(?m)^#define\s+((?:%s))(?:\s|$)" % rx, text)))
            # function-like feature macros (JBD2_FEATURE_*_FUNCS(...)) have '(' right after the name: not matched
            have = sum(1 for n, g in got.items() if g == grp)
            log.append("count %s %-20s #define-lines %d rows %d" % (s["name"], grp, plain, have))
            if plain != have:
                problems.append("%s: group %s: %d #define lines, %d rows" % (what, grp, plain, have))
    doc_tag = a.linux_tag
    doc_text = read_source_opt(a.src_root, "linux", doc_tag, DOC_PATH)
    if doc_text is None:
        must_be_absent_ok(doc_tag, REQUIRED_FROM[("linux", DOC_PATH)], "linux:" + DOC_PATH)
        absent.append(absent_row(doc_tag, "linux", DOC_PATH, DOC_PATH, REQUIRED_FROM[("linux", DOC_PATH)]))
        print("NOTE: linux:%s is not present at %s: the documentation check is not run "
              "(the plain define counts and the line check are the self-check)" % (DOC_PATH, doc_tag), file=sys.stderr)
        log.append("doc-check: skipped, no %s at %s" % (DOC_PATH, doc_tag))
    else:
        doc, sizes = parse_doc(doc_text)
        in_sync = (a.linux_tag == PINNED["linux"] and a.e2fsprogs_tag == PINNED["e2fsprogs"])
        for s in SOURCES:
            probs = []
            n = doc_check(s["name"], parsed[s["name"]][0], doc, sizes, probs)
            if s["name"] != "linux" and not in_sync:
                # the document is the linux tag's; the e2fsprogs copy is from another release, so a difference
                # is a note, not a failure
                for p in probs:
                    print("NOTE: %s (document of linux %s, e2fsprogs %s: different releases)"
                          % (p, a.linux_tag, a.e2fsprogs_tag), file=sys.stderr)
            else:
                problems += probs
            log.append("doc-check %s: %d field rows matched against %s" % (s["name"], n, DOC_PATH))
    # e2fsck/jfs_user.h: must define no on-disk item
    jt = read_source(a.src_root, NO_ONDISK_PATH[0], a.e2fsprogs_tag, NO_ONDISK_PATH[1])
    bad = re.findall(r"(?m)^#define\s+(JBD2_(?:FEATURE|FLAG|MAGIC)\w*|\w+_BLOCK)\b|^(?:typedef )?struct (journal_\w+|commit_header)\b", jt)
    log.append("jfs_user.h: on-disk definitions found: %d" % len(bad))
    if bad:
        problems.append("e2fsck/jfs_user.h defines on-disk items: %r" % (bad[:3],))

    # self-check 3: the line a row names, at the tag, contains the item's name
    for r in rows:
        src_name, _, rest = r[3].partition(":")
        path, _, ln = rest.rpartition(":")
        flines = parsed[src_name][2].split("\n")
        ln = int(ln)
        want = r[0].split(".")[-1]
        if not (1 <= ln <= len(flines)) or not re.search(r"\b%s\b" % re.escape(want), flines[ln - 1]):
            problems.append("line test: %s names %s line %d, which does not contain %s" % (r[0], r[3], ln, want))
    log.append("line-check: %d rows, each named line contains the item name" % len(rows))
    for l in log:
        print(l)
    if problems:
        for p in problems:
            print("SELF-CHECK FAILED: " + p, file=sys.stderr)
        sys.exit(1)
    rows.sort(key=lambda r: (r[1], r[0], r[3]))
    try:
        n = write_list(a.out, rows + absent, tags)
    except Fail as e:
        die(str(e))
    print("self-check passed; %d rows written to %s (%d parsed, %d not-present, %d merged as same-key duplicates)"
          % (n, a.out, len(rows), len(absent), len(rows) + len(absent) - n))


if __name__ == "__main__":
    main()
