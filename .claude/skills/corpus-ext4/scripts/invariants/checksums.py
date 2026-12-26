#!/usr/bin/env python3
"""List every function that computes or verifies a checksum in ext4, jbd2 and e2fsprogs' csum.c.

Run (Git Bash, from anywhere):
    ~/.venvs/corpus/Scripts/python .claude/skills/corpus-ext4/scripts/invariants/checksums.py \
        [--src-root DIR] [--linux-tag v7.3] [--e2fsprogs-tag v1.47.4] --out .corpus-work/ext4/lists/invariant/checksums.tsv

Needs: Python 3 with libclang (`pip install libclang`), and git when a tag is not checked out under
<src-root>/<name>/<tag> (then the files are read with `git show <tag>:<path>` from any checkout of that source
under <src-root>/<name>/*/).  --src-root defaults to $CORPUS_SRC or ~/.cache/corpus-src.

Method (corpus-discover section 2, narrow first, parse second):
  1. read the files of the scope (linux fs/ext4, fs/jbd2, include/linux/jbd2.h; e2fsprogs lib/ext2fs/csum.c);
  2. narrow by text: only files that mention csum, chksum, checksum, crc16 or crc32 are parsed;
  3. libclang (no includes, 60 s per file, 600 s total) lists the function definitions of each such file with their
     token-level calls; a function is listed when its name says csum/chksum/checksum or it calls a hashing primitive;
  4. every listed function must be in the MAP table below (structure and role) or in EXCLUDE (with a reason);
     an unknown function, or a mapped function that is not found, is an error;
  5. self-check: an independent text pass (column-0 brace function scanner, comments removed) must find the same
     csum-named definitions and the same primitive-calling functions per file as the parse.

Output TSV columns: item, group, value, key (item|group|value, unique), ref, how, notes; --at-tag NAME=TAG pins a source tag.  Exit status is non-zero on any missing file, parse
failure, timeout, unmapped or missing function, or self-check mismatch.  Nothing is printed in place of an error.
"""
import argparse
import json
import os
import re
import subprocess
import sys
import tempfile

LINUX_FILES = {  # expected files (a missing one is an error)
    "fs/ext4/ext4.h", "fs/ext4/bitmap.c", "fs/ext4/extents.c", "fs/ext4/inode.c", "fs/ext4/mmp.c",
    "fs/ext4/namei.c", "fs/ext4/orphan.c", "fs/ext4/super.c", "fs/ext4/xattr.c", "fs/ext4/fast_commit.c",
    "fs/ext4/ialloc.c", "fs/ext4/ioctl.c", "fs/ext4/resize.c", "fs/jbd2/commit.c", "fs/jbd2/journal.c",
    "fs/jbd2/recovery.c", "fs/jbd2/revoke.c", "include/linux/jbd2.h",
}
LINUX_SCOPE = ["fs/ext4", "fs/jbd2", "include/linux/jbd2.h"]
E2_FILES = {"lib/ext2fs/csum.c"}
E2_SCOPE = ["lib/ext2fs/csum.c"]

NARROW = re.compile(r"csum|chksum|checksum|crc16|crc32", re.I)
NAME_RE = re.compile(r"csum|chksum|checksum", re.I)
MACROGEN = re.compile(r"^ext4_(has|set|clear)_feature_")
PRIMS = {"ext4_chksum", "jbd2_chksum", "crc16", "crc32c", "crc32_be", "crc32_le", "crc32",
         "ext2fs_crc32c_le", "ext2fs_crc16", "ext2fs_crc32_be"}

# (source, function) -> list of (group, role, field).  field is the on-disk field that holds the value; the script
# checks that the name occurs in the scoped source text.
L, E = "linux", "e2fsprogs"
MAP = {
    (L, "ext4_chksum"): [("primitive", "compute", "crc32c")],
    (L, "jbd2_chksum"): [("primitive", "compute", "crc32c")],
    (L, "ext4_superblock_csum"): [("superblock", "compute", "s_checksum")],
    (L, "ext4_superblock_csum_verify"): [("superblock", "verify", "s_checksum")],
    (L, "ext4_superblock_csum_set"): [("superblock", "set", "s_checksum")],
    (L, "ext4_verify_csum_type"): [("superblock", "verify", "s_checksum_type")],
    (L, "ext4_init_metadata_csum"): [("superblock", "compute", "s_csum_seed (in-memory seed; on disk s_checksum_seed when the csum_seed feature is set)")],
    (L, "ext4_group_desc_csum"): [("group descriptor", "compute", "bg_checksum")],
    (L, "ext4_group_desc_csum_verify"): [("group descriptor", "verify", "bg_checksum")],
    (L, "ext4_group_desc_csum_set"): [("group descriptor", "set", "bg_checksum")],
    (L, "ext4_block_bitmap_csum_verify"): [("block bitmap", "verify", "bg_block_bitmap_csum_lo")],
    (L, "ext4_block_bitmap_csum_set"): [("block bitmap", "set", "bg_block_bitmap_csum_lo")],
    (L, "ext4_inode_bitmap_csum_verify"): [("inode bitmap", "verify", "bg_inode_bitmap_csum_lo")],
    (L, "ext4_inode_bitmap_csum_set"): [("inode bitmap", "set", "bg_inode_bitmap_csum_lo")],
    (L, "ext4_inode_csum"): [("inode", "compute", "i_checksum_lo")],
    (L, "ext4_inode_csum_verify"): [("inode", "verify", "i_checksum_lo")],
    (L, "ext4_inode_csum_set"): [("inode", "set", "i_checksum_lo")],
    (L, "__ext4_new_inode"): [("inode", "compute", "i_csum_seed (in-memory per-inode seed)")],
    (L, "__ext4_iget"): [("inode", "compute", "i_csum_seed (in-memory per-inode seed)")],
    (L, "ext4_reset_inode_seed"): [("inode", "compute", "i_csum_seed (in-memory per-inode seed)")],
    (L, "ext4_extent_block_csum"): [("extent block", "compute", "et_checksum")],
    (L, "ext4_extent_block_csum_verify"): [("extent block", "verify", "et_checksum")],
    (L, "ext4_extent_block_csum_set"): [("extent block", "set", "et_checksum")],
    (L, "ext4_dx_csum"): [("htree node", "compute", "dt_checksum")],
    (L, "ext4_dx_csum_verify"): [("htree node", "verify", "dt_checksum")],
    (L, "ext4_dx_csum_set"): [("htree node", "set", "dt_checksum")],
    (L, "ext4_dirblock_csum"): [("dirent block tail", "compute", "det_checksum")],
    (L, "ext4_dirblock_csum_verify"): [("dirent block tail", "verify", "det_checksum"),
                                       ("htree node", "verify", "dt_checksum")],
    (L, "ext4_dirblock_csum_set"): [("dirent block tail", "set", "det_checksum"),
                                    ("htree node", "set", "dt_checksum")],
    (L, "ext4_xattr_block_csum"): [("xattr block", "compute", "h_checksum")],
    (L, "ext4_xattr_block_csum_verify"): [("xattr block", "verify", "h_checksum")],
    (L, "ext4_xattr_block_csum_set"): [("xattr block", "set", "h_checksum")],
    (L, "ext4_xattr_inode_hash"): [("xattr ea_inode hash", "compute", "e_hash")],
    (L, "ext4_mmp_csum"): [("mmp", "compute", "mmp_checksum")],
    (L, "ext4_mmp_csum_verify"): [("mmp", "verify", "mmp_checksum")],
    (L, "ext4_mmp_csum_set"): [("mmp", "set", "mmp_checksum")],
    (L, "ext4_orphan_file_block_csum_verify"): [("orphan block", "verify", "ob_checksum")],
    (L, "ext4_orphan_file_block_trigger"): [("orphan block", "set", "ob_checksum")],
    (L, "ext4_fc_reserve_space"): [("fast commit tail", "compute", "fc_crc")],
    (L, "ext4_fc_write_tail"): [("fast commit tail", "set", "fc_crc")],
    (L, "ext4_fc_replay_scan"): [("fast commit tail", "verify", "fc_crc")],
    (L, "journal_load_superblock"): [("journal superblock", "compute", "j_csum_seed (in-memory seed)")],
    (L, "jbd2_journal_set_features"): [("journal superblock", "compute", "j_csum_seed (in-memory seed)")],
    (L, "jbd2_superblock_csum"): [("journal superblock", "compute", "s_checksum")],
    (L, "jbd2_descriptor_block_csum_set"): [("journal descriptor", "set", "t_checksum"),
                                            ("revoke block", "set", "t_checksum")],
    (L, "jbd2_descriptor_block_csum_verify"): [("journal descriptor", "verify", "t_checksum"),
                                               ("revoke block", "verify", "t_checksum")],
    (L, "jbd2_commit_block_csum_set"): [("commit block", "set", "h_chksum")],
    (L, "jbd2_commit_block_csum_verify"): [("commit block", "verify", "h_chksum")],
    (L, "jbd2_commit_block_csum_verify_partial"): [("commit block", "verify", "h_chksum")],
    (L, "jbd2_checksum_data"): [("commit block", "compute", "h_chksum")],
    (L, "calc_chksums"): [("commit block", "compute", "h_chksum")],
    (L, "jbd2_block_tag_csum_set"): [("journal block tag", "set", "t_checksum")],
    (L, "jbd2_block_tag_csum_verify"): [("journal block tag", "verify", "t_checksum")],
    # e2fsprogs lib/ext2fs/csum.c
    (E, "ext2fs_init_csum_seed"): [("e2fsprogs:superblock", "compute", "csum_seed (in-memory seed in the filesystem handle)")],
    (E, "ext2fs_verify_csum_type"): [("e2fsprogs:superblock", "verify", "s_checksum_type")],
    (E, "ext2fs_superblock_csum"): [("e2fsprogs:superblock", "compute", "s_checksum")],
    (E, "ext2fs_superblock_csum_verify"): [("e2fsprogs:superblock", "verify", "s_checksum")],
    (E, "ext2fs_superblock_csum_set"): [("e2fsprogs:superblock", "set", "s_checksum")],
    (E, "ext2fs_group_desc_csum"): [("e2fsprogs:group descriptor", "compute", "bg_checksum")],
    (E, "ext2fs_group_desc_csum_verify"): [("e2fsprogs:group descriptor", "verify", "bg_checksum")],
    (E, "ext2fs_group_desc_csum_set"): [("e2fsprogs:group descriptor", "set", "bg_checksum")],
    (E, "ext2fs_block_bitmap_csum_verify"): [("e2fsprogs:block bitmap", "verify", "bg_block_bitmap_csum_lo")],
    (E, "ext2fs_block_bitmap_csum_set"): [("e2fsprogs:block bitmap", "set", "bg_block_bitmap_csum_lo")],
    (E, "ext2fs_inode_bitmap_csum_verify"): [("e2fsprogs:inode bitmap", "verify", "bg_inode_bitmap_csum_lo")],
    (E, "ext2fs_inode_bitmap_csum_set"): [("e2fsprogs:inode bitmap", "set", "bg_inode_bitmap_csum_lo")],
    (E, "ext2fs_inode_csum"): [("e2fsprogs:inode", "compute", "i_checksum_lo")],
    (E, "ext2fs_inode_csum_verify"): [("e2fsprogs:inode", "verify", "i_checksum_lo")],
    (E, "ext2fs_inode_csum_set"): [("e2fsprogs:inode", "set", "i_checksum_lo")],
    (E, "ext2fs_extent_block_csum"): [("e2fsprogs:extent block", "compute", "et_checksum")],
    (E, "ext2fs_extent_block_csum_verify"): [("e2fsprogs:extent block", "verify", "et_checksum")],
    (E, "ext2fs_extent_block_csum_set"): [("e2fsprogs:extent block", "set", "et_checksum")],
    (E, "ext2fs_dx_csum"): [("e2fsprogs:htree node", "compute", "dt_checksum")],
    (E, "ext2fs_dx_csum_verify"): [("e2fsprogs:htree node", "verify", "dt_checksum")],
    (E, "ext2fs_dx_csum_set"): [("e2fsprogs:htree node", "set", "dt_checksum")],
    (E, "ext2fs_dirent_csum"): [("e2fsprogs:dirent block tail", "compute", "det_checksum")],
    (E, "ext2fs_dirent_csum_verify"): [("e2fsprogs:dirent block tail", "verify", "det_checksum")],
    (E, "ext2fs_dirent_csum_set"): [("e2fsprogs:dirent block tail", "set", "det_checksum")],
    (E, "ext2fs_dir_block_csum_verify"): [("e2fsprogs:dirent block tail", "verify", "det_checksum"),
                                          ("e2fsprogs:htree node", "verify", "dt_checksum")],
    (E, "ext2fs_dir_block_csum_set"): [("e2fsprogs:dirent block tail", "set", "det_checksum"),
                                       ("e2fsprogs:htree node", "set", "dt_checksum")],
    (E, "ext2fs_ext_attr_block_csum"): [("e2fsprogs:xattr block", "compute", "h_checksum")],
    (E, "ext2fs_ext_attr_block_csum_verify"): [("e2fsprogs:xattr block", "verify", "h_checksum")],
    (E, "ext2fs_ext_attr_block_csum_set"): [("e2fsprogs:xattr block", "set", "h_checksum")],
    (E, "ext2fs_mmp_csum"): [("e2fsprogs:mmp", "compute", "mmp_checksum")],
    (E, "ext2fs_mmp_csum_verify"): [("e2fsprogs:mmp", "verify", "mmp_checksum")],
    (E, "ext2fs_mmp_csum_set"): [("e2fsprogs:mmp", "set", "mmp_checksum")],
}

# csum-named or primitive-calling functions that neither compute nor verify a checksum themselves.
EXCLUDE = {
    (L, "ext4_has_group_desc_csum"): "predicate: tests the metadata_csum and gdt_csum features, hashes nothing",
    (L, "jbd2_journal_has_csum_v2or3"): "predicate: tests the journal csum v2 and v3 features, hashes nothing",
    (L, "__warn_no_space_for_csum"): "logging helper for a directory block with no room for the tail",
    (L, "set_journal_csum_feature_set"): "sets the journal csum feature bits through jbd2_journal_set_features; hashes nothing",
    (L, "ext4_setup_csum_trigger"): "registers a jbd2 buffer trigger for a metadata block; the checksum is computed by the trigger functions that are listed",
    (L, "ext4_set_bitmap_checksums"): "caller of the bitmap csum_set functions during resize; hashes nothing itself",
    (E, "ext2fs_set_gdt_csum"): "loops over the groups and calls ext2fs_group_desc_csum_set; hashes nothing itself",
    (E, "print_csum"): "debug print of a group descriptor checksum",
}

# Functions that verify or set a checksum inline by calling a compute function: found by text, one row per
# (enclosing function, role).  compute function -> group
INLINE_CALLERS = {(L, "jbd2_superblock_csum"): "journal superblock"}

# Call-site checks: a (source, function, group) row is only valid if the text pattern is found in the file within
# the window after the anchor line.  Used to show that revoke blocks go through the descriptor block functions.
CALLSITES = {
    (L, "jbd2_descriptor_block_csum_set", "revoke block"):
        ("fs/jbd2/revoke.c", r"jbd2_descriptor_block_csum_set\(", None),
    (L, "jbd2_descriptor_block_csum_verify", "revoke block"):
        ("fs/jbd2/recovery.c", r"jbd2_descriptor_block_csum_verify\(", r"JBD2_REVOKE_BLOCK"),
}


class Fail(Exception):
    pass


class Source:
    def __init__(self, root, name, tag):
        self.name, self.tag = name, tag
        base = os.path.join(root, name)
        d = os.path.join(base, tag)
        self.dir = d if os.path.isdir(d) else None
        self.git = None
        if self.dir is None:
            if os.path.isdir(base):
                for e in sorted(os.listdir(base)):
                    if os.path.exists(os.path.join(base, e, ".git")):
                        self.git = os.path.join(base, e)
                        break
            if self.git is None:
                raise Fail("no source for %s at %s under %s (no checkout of the tag, none to git show from)"
                           % (name, tag, root))
            r = subprocess.run(["git", "-C", self.git, "rev-parse", "--verify", "-q", tag + "^{commit}"],
                               capture_output=True, text=True)
            if r.returncode != 0:
                raise Fail("tag %s not found in %s" % (tag, self.git))

    def read(self, path):
        if self.dir:
            p = os.path.join(self.dir, path)
            if not os.path.isfile(p):
                raise Fail("missing file %s:%s at %s" % (self.name, path, self.tag))
            with open(p, "rb") as f:
                return f.read().decode("utf-8", "replace")
        r = subprocess.run(["git", "-C", self.git, "show", "%s:%s" % (self.tag, path)], capture_output=True)
        if r.returncode != 0:
            raise Fail("missing file %s:%s at %s" % (self.name, path, self.tag))
        return r.stdout.decode("utf-8", "replace")

    def files(self, scope):
        out = []
        for s in scope:
            if self.dir:
                p = os.path.join(self.dir, s)
                if os.path.isfile(p):
                    out.append(s)
                elif os.path.isdir(p):
                    for fn in sorted(os.listdir(p)):
                        if fn.endswith((".c", ".h")):
                            out.append(s + "/" + fn)
            else:
                r = subprocess.run(["git", "-C", self.git, "ls-tree", "-r", "--name-only", self.tag, "--", s],
                                   capture_output=True, text=True)
                if r.returncode != 0:
                    raise Fail("git ls-tree failed for %s" % s)
                out += [x for x in sorted(r.stdout.split()) if x.endswith((".c", ".h"))]
        return out


def strip_comments(text):
    """Remove comments and string literals, keep line structure."""
    def blank(m):
        return re.sub(r"[^\n]", " ", m.group(0))
    text = re.sub(r"/\*.*?\*/", blank, text, flags=re.S)
    text = re.sub(r"//[^\n]*", blank, text)
    text = re.sub(r'"(?:\\.|[^"\\\n])*"', lambda m: '"' + " " * (len(m.group(0)) - 2) + '"', text)
    return text


# ---------------------------------------------------------------- parse worker
def worker(path):
    import clang.cindex as ci
    idx = ci.Index.create()
    tu = idx.parse(path, args=["-x", "c", "-nostdinc", "-w", "-ferror-limit=0"])
    for d in tu.diagnostics:
        if d.severity >= ci.Diagnostic.Fatal and "file not found" not in d.spelling:
            print("fatal diagnostic: %s" % d.spelling, file=sys.stderr)
            return 3
    out = []
    for c in tu.cursor.get_children():
        if c.kind != ci.CursorKind.FUNCTION_DECL or not c.is_definition():
            continue
        if not c.location.file or os.path.abspath(c.location.file.name) != os.path.abspath(path):
            continue
        toks = [t for t in c.get_tokens()]
        calls = set()
        for i, t in enumerate(toks[:-1]):
            if t.kind == ci.TokenKind.IDENTIFIER and toks[i + 1].spelling == "(":
                calls.add(t.spelling)
        out.append({"name": c.spelling, "line": c.location.line, "start": c.extent.start.line,
                    "end": c.extent.end.line, "calls": sorted(calls)})
    json.dump(out, sys.stdout)
    return 0


def parse_file(text, base, timeout):
    with tempfile.TemporaryDirectory() as td:
        p = os.path.join(td, base)
        with open(p, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        try:
            r = subprocess.run([sys.executable, "-I", os.path.abspath(__file__), "--worker", p],
                               capture_output=True, text=True, timeout=timeout)
        except subprocess.TimeoutExpired:
            raise Fail("parse of %s timed out after %d s" % (base, timeout))
    if r.returncode != 0:
        raise Fail("parse of %s failed (exit %d): %s" % (base, r.returncode, r.stderr.strip()[:300]))
    try:
        return json.loads(r.stdout)
    except ValueError:
        raise Fail("parse of %s gave no JSON: %s" % (base, r.stdout[:200]))


# ---------------------------------------------------------------- text pass (independent)
SIG_SKIP = {"__attribute__", "__printf", "__must_check", "__maybe_unused", "__acquires", "__releases"}


def text_functions(text):
    """Column-0 '{' ... column-0 '}' scanner.  Returns {name: (name_line, start_line, end_line, body_text)}."""
    clean = strip_comments(text)
    lines = clean.split("\n")
    out = {}
    i = 0
    n = len(lines)
    while i < n:
        if lines[i].startswith("{") :
            j = i - 1
            sig = []
            while j >= 0 and lines[j].strip() and not lines[j].lstrip().startswith("#") \
                    and not lines[j].rstrip().endswith((";", "}")):
                sig.insert(0, j)
                j -= 1
            # K&R brace may sit on the signature's last line (not handled): require a signature
            if sig and "(" in " ".join(lines[k] for k in sig):
                joined = " ".join(lines[k] for k in sig)
                name = None
                for m in re.finditer(r"([A-Za-z_]\w*)\s*\(", joined):
                    if m.group(1) not in SIG_SKIP and not m.group(1).startswith("__attribute"):
                        name = m.group(1)
                        break
                k = i
                while k < n and not lines[k].startswith("}"):
                    k += 1
                if name:
                    nl = next((x for x in sig if re.search(r"\b%s\s*\(" % re.escape(name), lines[x])), sig[0])
                    out[name] = (nl + 1, sig[0] + 1, k + 1, "\n".join(lines[sig[0]:k + 1]))
                i = k
        elif lines[i].startswith("static inline") or re.match(r"^(static\s+)?(inline\s+)?\w[\w\s\*]*\b\w+\([^;]*\)\s*\{\s*$", lines[i]):
            # one-line-brace style, used in headers: "static inline u32 f(args) {"  (not used by ext4.h/jbd2.h)
            pass
        i += 1
    return out


def find_prim_calls(body):
    return sorted({p for p in PRIMS if re.search(r"\b%s\s*\(" % re.escape(p), body)})


def stmt_quotes(body, names):
    """Whitespace-normalised statements of the body that call one of names."""
    flat = re.sub(r"\s+", " ", body)
    res = []
    for m in re.finditer(r"[^;{}]*\b(?:%s)\s*\([^;{}]*;?" % "|".join(re.escape(x) for x in sorted(names)), flat):
        s = m.group(0).strip()
        if s not in res:
            res.append(s)
    return res


def csum_named_callees(body):
    return {m.group(1) for m in re.finditer(r"\b(\w*(?:csum|chksum|checksum)\w*)\s*\(", body, re.I)}


HEADER = "item\tgroup\tvalue\tkey\tref\thow\tnotes\n"


def keyed_rows(rows, fail):
    """(item, group, value, ref, how, notes) rows -> rows with the key column `item|group|value` after value.
    Calls fail() on a tab/newline in item, group or value, and on a key that is not unique within the list."""
    out, seen, dups = [], set(), []
    for r in rows:
        r = tuple(r)
        if any(c in x for x in r[:3] for c in "\t\n\r"):
            fail("tab or newline in item/group/value: %r" % (r[:3],))
        key = "%s|%s|%s" % r[:3]
        if key in seen:
            dups.append(key)
        seen.add(key)
        out.append(r[:3] + (key,) + r[3:])
    if dups:
        fail("%d duplicate key(s), first: %s" % (len(dups), "; ".join(dups[:5])))
    return out


def apply_at_tag(a, fail):
    for spec in a.at_tag:
        name, _, tag = spec.partition("=")
        if name == "linux" and tag:
            a.linux_tag = tag
        elif name == "e2fsprogs" and tag:
            a.e2fsprogs_tag = tag
        else:
            fail("--at-tag wants linux=TAG or e2fsprogs=TAG, got %r" % spec)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src-root", default=os.environ.get("CORPUS_SRC") or os.path.expanduser("~/.cache/corpus-src"))
    ap.add_argument("--linux-tag", default="v7.3")
    ap.add_argument("--e2fsprogs-tag", default="v1.47.4")
    ap.add_argument("--out", default=".corpus-work/ext4/lists/invariant/checksums.tsv")
    ap.add_argument("--at-tag", action="append", default=[], metavar="NAME=TAG",
                    help="pin a source tag: linux=TAG or e2fsprogs=TAG (repeatable; overrides --linux-tag/--e2fsprogs-tag)")
    ap.add_argument("--worker")
    ap.add_argument("--file-timeout", type=int, default=60)
    ap.add_argument("--total-timeout", type=int, default=600)
    a = ap.parse_args()
    apply_at_tag(a, lambda m: (_ for _ in ()).throw(Fail(m)))
    if a.worker:
        return worker(a.worker)
    if not a.out:
        ap.error("--out is required")
    import time
    t0 = time.time()

    sources = [(L, Source(a.src_root, "linux", a.linux_tag), LINUX_SCOPE, LINUX_FILES),
               (E, Source(a.src_root, "e2fsprogs", a.e2fsprogs_tag), E2_SCOPE, E2_FILES)]
    rows = []          # (item, group, value, ref, how, notes)
    check = {"parsed_csum_named": 0, "text_csum_named": 0, "parsed_prim_fn": 0, "text_prim_fn": 0}
    perfile = []
    alltext = {}
    seen_keys = set()
    unmapped = []

    for sname, src, scope, expected in sources:
        files = src.files(scope)
        missing = sorted(expected - set(files))
        if missing:
            raise Fail("expected files missing from %s at %s: %s" % (sname, src.tag, ", ".join(missing)))
        texts = {}
        for f in files:
            texts[f] = src.read(f)
            alltext[(sname, f)] = texts[f]
        cands = [f for f in files if NARROW.search(texts[f])]
        for f in sorted(expected):
            if f not in cands:
                raise Fail("expected file %s:%s does not mention any checksum" % (sname, f))
        for f in cands:
            if time.time() - t0 > a.total_timeout:
                raise Fail("total time limit %d s exceeded" % a.total_timeout)
            parsed = parse_file(texts[f], os.path.basename(f), a.file_timeout)
            tfun = text_functions(texts[f])
            pmap = {}
            for d in parsed:
                if d["end"] < d["start"]:
                    raise Fail("bad extent for %s in %s" % (d["name"], f))
                pmap[d["name"]] = d
            # relevant functions by parse and by an independent text pass.  Accessors that a macro generates
            # (EXT4_FEATURE_*_FUNCS) are seen by the parser only; a definition the parser drops (a header it
            # cannot fully read without its includes) is taken from the text pass and marked text-only.  Any other
            # difference is a self-check failure.
            p_named = {n for n in pmap if NAME_RE.search(n) and not MACROGEN.match(n)}
            p_prim = {n for n, d in pmap.items() if PRIMS & set(d["calls"])}
            t_named = {n for n in tfun if NAME_RE.search(n)}
            t_prim = {n for n, v in tfun.items() if find_prim_calls(v[3])}
            lost = (t_named | t_prim) - set(pmap)
            if (p_named - t_named) or (p_prim - t_prim) or ((t_named - p_named) - lost) or ((t_prim - p_prim) - lost):
                raise Fail("self-check: definitions differ in %s:%s: parse-only %s, text-only (parser kept them) %s"
                           % (sname, f, sorted((p_named - t_named) | (p_prim - t_prim)),
                              sorted(((t_named - p_named) | (t_prim - p_prim)) - lost)))
            for n in sorted(lost):
                sys.stderr.write(("text-only" + chr(9) + "%s" + chr(9) + "%s:%s:%d" + chr(9) + "dropped by the parser, found by the text pass" + chr(10))
                                 % (n, sname, f, tfun[n][0]))
            check["parsed_csum_named"] += len(p_named | (t_named & lost))
            check["text_csum_named"] += len(t_named)
            check["parsed_prim_fn"] += len(p_prim | (t_prim & lost))
            check["text_prim_fn"] += len(t_prim)
            perfile.append((sname, f, len(t_named), len(t_prim)))
            for n in sorted(t_named | t_prim):
                d = pmap.get(n) or {"line": tfun[n][0]}
                how = "parsed" if n in pmap else "text-only"
                key = (sname, n)
                if key in EXCLUDE:
                    seen_keys.add(key)
                    sys.stderr.write("excluded\t%s\t%s:%s:%d\t%s\n" % (n, sname, f, d["line"], EXCLUDE[key]))
                    continue
                if key not in MAP:
                    unmapped.append("%s (%s:%s:%d)" % (n, sname, f, d["line"]))
                    continue
                if key in seen_keys:
                    raise Fail("function %s defined twice in %s" % (n, sname))
                seen_keys.add(key)
                body = tfun[n][3]
                prims = find_prim_calls(body)
                callees = csum_named_callees(body) - {n}
                qs = stmt_quotes(body, set(prims) | callees)
                for (group, role, field) in MAP[key]:
                    if not any(re.search(r"\b%s\b" % re.escape(field.split()[0]), t) for (s2, _), t in alltext.items()
                               if s2 == sname):
                        raise Fail("field %s of %s not found in the %s sources" % (field, n, sname))
                    seed = ""
                    m = re.search(r"\b(?:%s)\s*\(\s*([^,]+),"
                                  % "|".join(re.escape(x) for x in sorted(prims)), body) if prims else None
                    if m:
                        seed = "; first argument of the hash call: `%s`" % re.sub(r"\s+", " ", m.group(1)).strip()
                    extra = ""
                    cs = CALLSITES.get((sname, n, group))
                    if cs:
                        cf, pat, anchor = cs
                        ct = strip_comments(src.read(cf)).split("\n")
                        hit = None
                        start = 0
                        if anchor:
                            ai = [i for i, l in enumerate(ct) if re.search(anchor, l)]
                            if not ai:
                                raise Fail("call-site anchor %s not found in %s" % (anchor, cf))
                            start = ai[0]
                        for i in range(start, min(len(ct), start + 40 if anchor else len(ct))):
                            if re.search(pat, ct[i]):
                                hit = i + 1
                                break
                        if not hit:
                            raise Fail("call site %s not found in %s" % (pat, cf))
                        extra = "; also used for this structure at %s:%s:%d" % (sname, cf, hit)
                    quote = " | ".join(qs[:4]) if qs else "calls no hash or csum function directly"
                    notes = "%s%s%s; code: %s" % (("holds " + field) if "(" in field else ("field `%s`" % field), seed, extra, quote)
                    notes = re.sub(r"[\t\r\n]+", " ", notes)
                    rows.append((n, group, role, "%s:%s:%d" % (sname, f, d["line"]), how, notes))

            # inline verify/set callers of compute functions listed in INLINE_CALLERS
            for (s2, comp), group in INLINE_CALLERS.items():
                if s2 != sname:
                    continue
                for n, v in sorted(tfun.items()):
                    if n == comp:
                        continue
                    body = v[3]
                    for ln in body.split("\n"):
                        if re.search(r"\b%s\s*\(" % comp, ln):
                            if re.search(r"(!=|==)\s*%s\s*\(|%s\s*\([^)]*\)\s*(!=|==)" % (comp, comp), ln):
                                role = "verify"
                            elif re.search(r"=\s*%s\s*\(" % comp, ln):
                                role = "set"
                            else:
                                raise Fail("cannot classify call of %s in %s:%s: %s" % (comp, f, n, ln.strip()))
                            d = pmap.get(n)
                            if d is None:
                                raise Fail("caller %s of %s is not in the parse of %s" % (n, comp, f))
                            seen_keys.add((sname, n))
                            q = re.sub(r"\s+", " ", ln.strip())
                            rows.append((n, group, role, "%s:%s:%d" % (sname, f, d["line"]), "parsed",
                                         "inline %s of field `s_checksum` through `%s`; code: %s" % (role, comp, q)))

    if unmapped:
        raise Fail("unmapped functions, add them to MAP or EXCLUDE: " + "; ".join(unmapped))
    for key in list(MAP) + list(EXCLUDE):
        if key not in seen_keys:
            raise Fail("expected function %s:%s not found in the sources" % key)

    rows = sorted(set(rows), key=lambda r: (r[1], r[0], r[2], r[3], r[5]))
    rows = keyed_rows(rows, lambda m: (_ for _ in ()).throw(Fail(m)))
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with open(a.out, "w", encoding="utf-8", newline="\n") as f:
        f.write(HEADER)
        for r in rows:
            f.write("\t".join(r) + "\n")

    # self-check summary and counts
    ok = (check["parsed_csum_named"] == check["text_csum_named"] and check["parsed_prim_fn"] == check["text_prim_fn"])
    # every structure with a verify has a set
    groups = {}
    for r in rows:
        groups.setdefault(r[1], set()).add(r[2])
    noset = sorted(g for g, v in groups.items() if "verify" in v and "set" not in v)
    sys.stderr.write("self-check: csum-named definitions parse=%d text=%d; primitive-calling functions parse=%d text=%d: %s\n"
                     % (check["parsed_csum_named"], check["text_csum_named"], check["parsed_prim_fn"],
                        check["text_prim_fn"], "PASS" if ok else "FAIL"))
    for s, f, nn, npf in perfile:
        sys.stderr.write("per-file\t%s:%s\tcsum-named=%d\tprimitive-calling=%d\n" % (s, f, nn, npf))
    if noset:
        sys.stderr.write("verify without set: %s\n" % ", ".join(noset))
    by_g = {}
    by_h = {}
    for r in rows:
        by_g[r[1]] = by_g.get(r[1], 0) + 1
        by_h[r[4]] = by_h.get(r[4], 0) + 1
    sys.stderr.write("rows=%d\n" % len(rows))
    for g in sorted(by_g):
        sys.stderr.write("group\t%s\t%d\n" % (g, by_g[g]))
    for h in sorted(by_h):
        sys.stderr.write("how\t%s\t%d\n" % (h, by_h[h]))
    if not ok:
        raise Fail("self-check mismatch")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Fail as e:
        sys.stderr.write("ERROR: %s\n" % e)
        sys.exit(2)
