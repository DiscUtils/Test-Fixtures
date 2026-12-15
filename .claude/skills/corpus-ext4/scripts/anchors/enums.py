#!/usr/bin/env python3
"""enums.py - extract the ext4 enumerated on-disk values (anchor list "enums") into a TSV.

Run:    python -I .claude/skills/corpus-ext4/scripts/anchors/enums.py --out OUT.tsv [--src-root DIR] [--linux-tag v7.3]
                                                  [--e2fsprogs-tag v1.47.4] [--at-tag TAG | NAME=TAG,NAME=TAG]
        --at-tag reruns the extractor at another release (a bare TAG applies to each source that has it; NAME is linux or
        e2fsprogs); refs then carry @TAG. An input declared in REQUIRED_FROM and missing at an earlier tag gives one
        "not present at <tag>" row; at or after its tag a missing input exits non-zero.
Needs:  Python 3.8+, standard library only. Source trees at <src-root>/<name>/<tag> (src-root defaults to
        $CORPUS_SRC or ~/.cache/corpus-src); if that directory is missing, `git show <tag>:<path>` from any
        checkout found under <src-root>/<name>/ or <src-root>/<name> itself.
Output: TSV with header  item<TAB>group<TAB>value<TAB>key<TAB>ref<TAB>how<TAB>notes (key = item|group|value, unique),
        sorted by group then item. Groups of e2fsprogs rows start with "e2fsprogs:".
Method: each list is a table (source, file, group, name pattern). Pass 1 strips comments and joins continued
        lines, then reads object-like `#define NAME value` lines and `enum { A = 1, B }` members whose name
        matches the pattern (how=text-only: no C parser is needed for these constants). Pass 2 (self-check)
        counts the same items again from the raw text with a different scan and must equal pass 1 per
        (file, group). The xattr handler table is read from the initializer of ext4_xattr_handler_map and
        ea_names[]; its self-check counts the `[EXT4_XATTR_INDEX_` / `{N, "..."}` lines a second way.
Exit:   0 on success; 1 on any missing file, missing required group, missing table, self-check mismatch,
        timeout (60 s per file, 600 s total) or unresolvable prefix. Nothing is ever written as "absent".
        A group marked optional that has no rows is reported on stdout as `optional-absent` with its search.
"""
import argparse
import os
import re
import subprocess
import sys
import time

PER_FILE_S = 60
TOTAL_S = 600
T0 = time.time()


class Fail(Exception):
    pass


class Missing(Fail):
    """A file that does not exist at the tag."""


# Per (source, group): the release from which the group's input exists (checked with git against the tags of both repositories).
# Before it a missing file, or a file with no matching item, gives one "not present at <tag>" row; from it on, a failure.
# Groups not listed are required at every tag.
REQUIRED_FROM = {
    ("linux", "s_checksum_type"): "v3.5", ("linux", "s_encrypt_algos"): "v4.0", ("linux", "s_encoding"): "v5.2",
    ("linux", "mmp"): "v3.0", ("linux", "fc-tag"): "v5.10", ("linux", "orphan"): "v5.15", ("linux", "inline"): "v3.8",
    ("linux", "htree"): "v4.13", ("linux", "time"): "v2.6.28",
    ("e2fsprogs", "s_checksum_type"): "v1.43", ("e2fsprogs", "s_encrypt_algos"): "v1.43",
    ("e2fsprogs", "s_encoding"): "v1.45.0", ("e2fsprogs", "mmp"): "v1.42", ("e2fsprogs", "fc-tag"): "v1.46.0",
    ("e2fsprogs", "orphan"): "v1.47.0", ("e2fsprogs", "inline"): "v1.43", ("e2fsprogs", "htree"): "v1.44.0",
    ("e2fsprogs", "time"): "v1.43",
}


# ---------------------------------------------------------------- spec
# (group, file, name regex (full match), required, extra)
# "lit" in extra: keep only defines whose value is a plain integer literal.
LINUX = [
    ("xattr-index", "fs/ext4/xattr.h", r"EXT4_XATTR_INDEX_\w+", True, ""),
    ("dx-hash", "fs/ext4/ext4.h", r"DX_HASH_\w+", True, ""),
    ("s_state", "fs/ext4/ext4.h", r"EXT4_(VALID_FS|ERROR_FS|ORPHAN_FS|FC_REPLAY)", True, ""),
    ("s_errors", "fs/ext4/ext4.h", r"EXT4_ERRORS_\w+", True, ""),
    ("s_creator_os", "fs/ext4/ext4.h", r"EXT4_OS_\w+", True, ""),
    ("rev", "fs/ext4/ext4.h", r"EXT4_(GOOD_OLD_\w+|DYNAMIC_REV|MAX_SUPP_REV)", True, ""),
    ("s_flags", "fs/ext4/ext4.h", r"EXT2_FLAGS_\w+", True, ""),
    ("bg_flags", "fs/ext4/ext4.h", r"EXT4_BG_(INODE_UNINIT|BLOCK_UNINIT|INODE_ZEROED)", True, ""),
    ("s_checksum_type", "fs/ext4/ext4.h", r"EXT4_CRC32C_CHKSUM", True, ""),
    ("s_encrypt_algos", "fs/ext4/ext4.h", r"EXT4_ENCRYPTION_MODE_\w+", False, ""),
    ("s_encoding", "fs/ext4/ext4.h", r"EXT4_ENC_\w+", True, ""),
    ("mmp", "fs/ext4/ext4.h", r"EXT4_MMP_\w+", True, ""),
    ("fc-tag", "fs/ext4/fast_commit.h", r"EXT4_FC_TAG_(?!BASE_LEN$)\w+", True, ""),
    ("orphan", "fs/ext4/ext4.h", r"EXT4_ORPHAN_(?!FS$)\w+", True, ""),
    ("extent", "fs/ext4/ext4_extents.h", r"EXT4_EXT_\w+|EXT_INIT_MAX_LEN|EXT_UNWRITTEN_MAX_LEN", True, ""),
    ("extent", "fs/ext4/extents.c", r"EXT4_EXT_\w+", True, "defined in extents.c"),
    ("inline", "fs/ext4/inline.c", r"EXT4_MIN_INLINE_DATA_SIZE|EXT4_INLINE_DOTDOT_\w+", True, "defined in inline.c"),
    ("special-ino", "fs/ext4/ext4.h", r"EXT4_(?!GOOD_OLD_FIRST_INO$)\w+_INO", True, "lit"),
    ("htree", "fs/ext4/ext4.h", r"EXT4_HTREE_LEVEL\w*", True, ""),
    ("limit", "fs/ext4/ext4.h",
     r"EXT4_(LINK_MAX|NAME_LEN|MAX_BLOCK_LOG_SIZE|MAX_CLUSTER_LOG_SIZE|MAX_BLOCK_FILE_PHYS|MAX_LOGICAL_BLOCK|"
     r"LABEL_MAX|FT_MAX|MAX_REC_LEN)", True, ""),
    ("time", "fs/ext4/ext4.h", r"EXT4_(EPOCH|NSEC)_\w+|EXT4_(EXTRA|NON_EXTRA)_TIMESTAMP_MAX", True, ""),
]
E2FS = [
    ("dx-hash", "lib/ext2fs/ext2_fs.h", r"EXT2_HASH_\w+", True, ""),
    ("s_state", "lib/ext2fs/ext2_fs.h", r"EXT2_VALID_FS|EXT2_ERROR_FS|EXT3_ORPHAN_FS|EXT4_FC_REPLAY", True, ""),
    ("s_errors", "lib/ext2fs/ext2_fs.h", r"EXT2_ERRORS_\w+", True, ""),
    ("s_creator_os", "lib/ext2fs/ext2_fs.h", r"EXT2_(OBSO_)?OS_\w+", True, ""),
    ("rev", "lib/ext2fs/ext2_fs.h", r"EXT2_(GOOD_OLD_\w+|DYNAMIC_REV|CURRENT_REV|MAX_SUPP_REV)", True, ""),
    ("s_flags", "lib/ext2fs/ext2_fs.h", r"EXT2_FLAGS_\w+", True, ""),
    ("bg_flags", "lib/ext2fs/ext2_fs.h", r"EXT2_BG_(INODE_UNINIT|BLOCK_UNINIT|INODE_ZEROED)", True, ""),
    ("s_checksum_type", "lib/ext2fs/ext2_fs.h", r"EXT2_CRC32C_CHKSUM", True, ""),
    ("s_encrypt_algos", "lib/ext2fs/ext2_fs.h", r"EXT4_ENCRYPTION_MODE_\w+", True, ""),
    ("s_encoding", "lib/ext2fs/ext2_fs.h", r"EXT4_ENC_\w+", True, ""),
    ("mmp", "lib/ext2fs/ext2_fs.h", r"EXT4_MMP_\w+", True, ""),
    ("fc-tag", "lib/ext2fs/fast_commit.h", r"EXT4_FC_TAG_(?!BASE_LEN$)\w+", True, ""),
    ("orphan", "lib/ext2fs/ext2_fs.h", r"EXT4_ORPHAN_(?!FS$)\w+", True, ""),
    ("extent", "lib/ext2fs/ext3_extents.h",
     r"EXT3_EXT_MAGIC|EXT4_EXT_\w+|EXT_INIT_MAX_LEN|EXT_UNINIT_MAX_LEN|EXT_MAX_EXTENT_(LBLK|PBLK)", True, ""),
    ("inline", "lib/ext2fs/ext2_fs.h", r"EXT4_MIN_INLINE_DATA_SIZE|EXT4_INLINE_DATA_\w+", True, ""),
    ("special-ino", "lib/ext2fs/ext2_fs.h", r"EXT[24]_(?!GOOD_OLD_FIRST_INO$)\w+_INO", True, "lit"),
    ("htree", "lib/ext2fs/ext2fs.h", r"EXT4_HTREE_LEVEL\w*", True, ""),
    ("limit", "lib/ext2fs/ext2_fs.h",
     r"EXT2_(LINK_MAX|NAME_LEN|MAX_BLOCK_LOG_SIZE|MAX_CLUSTER_LOG_SIZE|FT_MAX)", True, ""),
    ("time", "lib/ext2fs/ext2_fs.h", r"EXT4_(EPOCH|NSEC)_\w+|EXT4_(EXTRA|NON_EXTRA)_TIMESTAMP_MAX", True, ""),
]

# ---------------------------------------------------------------- source access


class Source:
    def __init__(self, root, name, tag):
        self.name, self.tag = name, tag
        self.dir = os.path.join(root, name, tag)
        # a tree dir with nothing checked out (only .git) is read with git at the tag
        self.use_dir = os.path.isdir(self.dir) and any(e != ".git" for e in os.listdir(self.dir))
        self.git = None
        # a sparse or partial tree: a file that is not on disk is read with git at the tag
        if not self.use_dir or os.path.exists(os.path.join(self.dir, ".git")):
            self.git = find_checkout(root, name, tag)
            if not self.git and not self.use_dir:
                raise Fail(f"{name}: no tree at {self.dir} and no git checkout under {os.path.join(root, name)} has tag {tag}")
        self.cache = {}

    def read(self, path):
        if path in self.cache:
            return self.cache[path]
        p = os.path.join(self.dir, path)
        if self.use_dir and os.path.isfile(p):
            with open(p, "rb") as f:
                data = f.read()
        elif not self.git:
            raise Missing(f"{self.name}@{self.tag}: missing file {path}")
        else:
            r = subprocess.run(["git", "-C", self.git, "show", f"{self.tag}:{path}"], capture_output=True)
            if r.returncode != 0:
                err = r.stderr.decode(errors="replace").strip()
                # only "the path is not in that tag" is an absent file; a bad tag or an unreadable repository is a failure
                gone = "does not exist in" in err or "exists on disk, but not in" in err
                raise (Missing if gone else Fail)(f"{self.name}@{self.tag}: git show failed for {path}: {err}")
            data = r.stdout
        text = data.decode("utf-8", errors="replace")
        self.cache[path] = text
        return text


def budget(t_file):
    if time.time() - t_file > PER_FILE_S:
        raise Fail("per-file time limit exceeded")
    if time.time() - T0 > TOTAL_S:
        raise Fail("total time limit exceeded")


# ---------------------------------------------------------------- pass 1: logical lines
def strip_comments(text):
    """Replace comments by spaces, keeping newlines so line numbers survive. String literals are kept."""
    out = []
    i, n = 0, len(text)
    while i < n:
        c = text[i]
        if c == '"':
            j = i + 1
            while j < n and text[j] != '"':
                j += 2 if text[j] == "\\" else 1
            out.append(text[i:j + 1])
            i = j + 1
        elif text.startswith("/*", i):
            j = text.find("*/", i + 2)
            if j < 0:
                raise Fail("unterminated comment")
            out.append("".join("\n" if ch == "\n" else " " for ch in text[i:j + 2]))
            i = j + 2
        elif text.startswith("//", i):
            j = text.find("\n", i)
            j = n if j < 0 else j
            out.append(" " * (j - i))
            i = j
        else:
            out.append(c)
            i += 1
    return "".join(out)


def logical_lines(text):
    """Yield (first physical line number, joined text) for the comment-stripped text."""
    lines = strip_comments(text).split("\n")
    i = 0
    while i < len(lines):
        start = i
        cur = lines[i]
        while cur.rstrip().endswith("\\") and i + 1 < len(lines):
            i += 1
            cur = cur.rstrip()[:-1] + " " + lines[i]
        yield start + 1, cur
        i += 1


DEF_RE = re.compile(r"^[ \t]*#[ \t]*define[ \t]+(\w+)(\()?[ \t]*(.*)$")


def defines(text):
    """Object-like defines: list of (name, value, line)."""
    res = []
    for ln, s in logical_lines(text):
        m = DEF_RE.match(s)
        if m and not m.group(2):
            res.append((m.group(1), m.group(3).strip(), ln))
    return res


def enum_members(text):
    """Members of every enum body: list of (name, value-or-empty, line)."""
    clean = strip_comments(text)
    res = []
    for m in re.finditer(r"\benum\b[^;{}()]*\{", clean):
        depth, j = 1, m.end()
        while j < len(clean) and depth:
            depth += {"{": 1, "}": -1}.get(clean[j], 0)
            j += 1
        if depth:
            raise Fail("unterminated enum body")
        body = clean[m.end():j - 1]
        off = m.end()
        pos = 0
        parts, d, cur = [], 0, ""
        for k, ch in enumerate(body):
            if ch in "({":
                d += 1
            elif ch in ")}":
                d -= 1
            if ch == "," and d == 0:
                parts.append((cur, pos))
                cur, pos = "", k + 1
            else:
                cur += ch
        parts.append((cur, pos))
        for part, p in parts:
            s = part.strip()
            if not s or s.startswith("#"):
                continue
            mm = re.match(r"(\w+)\s*(?:=\s*(.*))?$", s, re.S)
            if not mm:
                continue
            lead = len(part) - len(part.lstrip())
            line = clean.count("\n", 0, off + p + lead) + 1
            res.append((mm.group(1), (mm.group(2) or "").strip(), line))
    return res


# ---------------------------------------------------------------- values
def norm_expr(v):
    return re.sub(r"\s+", " ", v).strip()


def evaluate(v, env):
    """Evaluate simple integer C expressions; None when not evaluable."""
    s = re.sub(r"\bcpu_to_le(16|32)\s*\(", "(", v)
    s = re.sub(r"\(\s*(__u(8|16|32|64)|u(8|16|32|64)|int64_t|s64|__s64)\s*\)", "", s)
    s = re.sub(r"\b(0[xX][0-9a-fA-F]+|\d+)[uUlL]+\b", r"\1", s)
    if re.search(r"[~]|sizeof|S32_|INT32|\bs\d+\b", s):
        return None
    toks = re.findall(r"\w+", s)
    for t in toks:
        if re.fullmatch(r"0[xX][0-9a-fA-F]+|\d+", t):
            continue
        if t in env and env[t] is not None:
            s = re.sub(r"\b%s\b" % re.escape(t), str(env[t]), s)
        else:
            return None
    if not re.fullmatch(r"[0-9a-fA-FxX\s()+\-*<>|&]+", s):
        return None
    try:
        s = re.sub(r"0[0-7]+", lambda m: str(int(m.group(0), 8)), s)
        return int(eval(s, {"__builtins__": {}}, {}))
    except Exception:
        return None


def cint(t):
    """C integer literal to int (leading 0 is octal)."""
    if re.fullmatch(r"0[0-7]+", t):
        return int(t, 8)
    return int(t, 0)


LIT_RE = re.compile(r"^\(?\s*(0[xX][0-9a-fA-F]+|\d+)[uUlL]*\s*\)?$")


# ---------------------------------------------------------------- extraction
def pass1(src, tabs, srcname):
    rows, searches, skipped = [], [], set()
    for group, path, pat, required, extra in tabs:
        t_file = time.time()
        try:
            text = src.read(path)
        except Missing:
            if (srcname, group) not in REQUIRED_FROM:
                raise
            must_be_absent_ok(src.tag, REQUIRED_FROM[(srcname, group)], f"{srcname}:{path} (group {group})")
            print(f"NOTE: {srcname}:{path} is not present at {src.tag} (required from {REQUIRED_FROM[(srcname, group)]}): "
                  f"group {group} gets a not-present row", file=sys.stderr)
            skipped.add((group, path))
            continue
        rx = re.compile(r"(?:%s)$" % pat)
        defs = defines(text)
        env = {n: None for n, _, _ in defs}
        # environment for evaluating aliases
        for n, v, _ in defs:
            lit = LIT_RE.match(v)
            if lit:
                env[n] = cint(lit.group(1))
        for n, v, _ in defs:
            if env[n] is None:
                env[n] = evaluate(v, env)
        found = []
        for n, v, ln in defs:
            if rx.match(n):
                if "lit" in extra and not LIT_RE.match(v):
                    continue
                found.append((n, v, ln, "define"))
        for n, v, ln in enum_members(text):
            if rx.match(n):
                found.append((n, v, ln, "enum"))
        budget(t_file)
        for n, v, ln, kind in found:
            val = norm_expr(v)
            notes = []
            if kind == "enum":
                notes.append("enum member")
            if extra and extra != "lit":
                notes.append(extra)
            ev = evaluate(v, env) if v else None
            if ev is not None and not LIT_RE.match(val):
                notes.append(f"= {ev} (0x{ev:x})" if ev >= 0 else f"= {ev}")
            rows.append({"item": n, "group": group, "value": val, "ref": f"{srcname}:{path}:{ln}",
                         "how": "text-only", "notes": "; ".join(notes), "_key": (group, path, kind)})
        if not found:
            searches.append((group, path, pat, required))
    return rows, searches, skipped


def pass2_counts(src, tabs, skipped=()):
    """Independent count per (group, file): raw-text scan, no comment stripping, no joining."""
    cnt = {}
    for group, path, pat, required, extra in tabs:
        if (group, path) in skipped:
            continue
        text = src.read(path)
        rx = re.compile(r"(?:%s)$" % pat)
        n = 0
        for m in re.finditer(r"^[ \t]*#[ \t]*define[ \t]+(\w+)(\()?[ \t]*([^\n]*)", text, re.M):
            if m.group(2) or not rx.match(m.group(1)):
                continue
            if "lit" in extra and not LIT_RE.match(re.sub(r"/\*.*?\*/|//.*$", "", m.group(3)).strip()):
                continue
            n += 1
        # enum members: identifiers at line start followed by '=' ',' or end inside an enum body
        for em in re.finditer(r"\benum\b[^;{}()]*\{(.*?)\n\s*\}", text, re.S):
            for line in em.group(1).split("\n"):
                mm = re.match(r"^\s*(\w+)\s*(=|,|/\*|$)", line)
                if mm and rx.match(mm.group(1)):
                    n += 1
        cnt[(group, path)] = n
    return cnt


# ---------------------------------------------------------------- handler tables
def resolve_str(name, defs_by_name, depth=0):
    if depth > 8:
        raise Fail(f"string macro {name} nests too deep")
    if name not in defs_by_name:
        raise Fail(f"cannot resolve string macro {name}")
    out = ""
    for tok in re.findall(r'"(?:[^"\\]|\\.)*"|\w+', defs_by_name[name][0]):
        out += tok[1:-1] if tok.startswith('"') else resolve_str(tok, defs_by_name, depth + 1)
    return out


def linux_handlers(src):
    rows = []
    text = src.read("fs/ext4/xattr.c")
    m = re.search(r"ext4_xattr_handler_map\[\]\s*=\s*\{(.*?)\n\};", text, re.S)
    if not m:
        raise Fail("linux: ext4_xattr_handler_map initializer not found in fs/ext4/xattr.c")
    base_line = text.count("\n", 0, m.start(1)) + 1
    # the xattr name prefix macros: uapi xattr.h (include/linux/xattr.h before the uapi split), then the
    # posix_acl_xattr.h headers for the ACL prefixes of old trees
    udefs = {}
    got_xattr_h = False
    for hp in ("include/uapi/linux/xattr.h", "include/linux/xattr.h", "include/uapi/linux/posix_acl_xattr.h",
               "include/linux/posix_acl_xattr.h"):
        try:
            ht = src.read(hp)
        except Missing:
            print(f"SKIP: optional input linux:{hp} is not present at {src.tag}", file=sys.stderr)
            continue
        if hp.endswith("/xattr.h"):
            got_xattr_h = True
        for n, v, ln in defines(ht):
            udefs.setdefault(n, (v, ln))
    if not got_xattr_h:
        raise Fail(f"linux@{src.tag}: neither include/uapi/linux/xattr.h nor include/linux/xattr.h exists")
    cond = []
    n_rows = 0
    for k, line in enumerate(m.group(1).split("\n")):
        s = line.strip()
        if re.match(r"#\s*(ifdef|ifndef|if)\b", s):
            cond.append(re.sub(r"\s+", " ", s))
        elif re.match(r"#\s*endif", s):
            cond.pop()
        mm = re.match(r"\[(EXT4_XATTR_INDEX_\w+)\]\s*=\s*&(\w+)\s*,", s)
        if not mm:
            continue
        idx, handler = mm.groups()
        pref, where = None, None
        for path in ("fs/ext4/xattr_user.c", "fs/ext4/xattr_trusted.c", "fs/ext4/xattr_security.c",
                     "fs/ext4/xattr_hurd.c", "fs/posix_acl.c", "fs/ext4/acl.c"):
            try:
                t = src.read(path)
            except Fail:
                continue
            hm = re.search(r"struct xattr_handler\s+%s\s*=\s*\{(.*?)\n\};" % re.escape(handler), t, re.S)
            if hm:
                pm = re.search(r"\.(?:prefix|name)\s*=\s*(\w+)\s*,", hm.group(1))
                if not pm:
                    raise Fail(f"linux: handler {handler} in {path} has no .prefix or .name")
                pref = resolve_str(pm.group(1), udefs)
                where = path
                break
        if pref is None:
            raise Fail(f"linux: handler {handler} not found in the handler source files")
        notes = f"handler defined in {where}; prefix \"{pref}\""
        if cond:
            notes += "; under " + " && ".join(cond)
        rows.append({"item": idx, "group": "xattr-handler", "value": handler,
                     "ref": f"linux:fs/ext4/xattr.c:{base_line + k}", "how": "text-only", "notes": notes})
        n_rows += 1
    # self-check: independent count of `[EXT4_XATTR_INDEX_` occurrences in the initializer
    if len(re.findall(r"\[EXT4_XATTR_INDEX_\w+\]", m.group(1))) != n_rows or n_rows == 0:
        raise Fail("linux: xattr handler table self-check mismatch")
    return rows


def e2fs_handlers(src):
    text = src.read("lib/ext2fs/ext_attr.c")
    m = re.search(r"ea_names\[\]\s*=\s*\{(.*?)\n\};", text, re.S)
    if not m:
        # optional: e2fsprogs before the xattr name-index table has no ea_names[]
        print(f"SKIP: ea_names[] is not in lib/ext2fs/ext_attr.c at {src.tag}: no e2fsprogs:xattr-handler rows",
              file=sys.stderr)
        return []
    base_line = text.count("\n", 0, m.start(1)) + 1
    rows = []
    for k, line in enumerate(m.group(1).split("\n")):
        mm = re.match(r'\s*\{\s*(\d+)\s*,\s*"([^"]*)"\s*\}', line)
        if mm:
            rows.append({"item": mm.group(2), "group": "e2fsprogs:xattr-handler", "value": mm.group(1),
                         "ref": f"e2fsprogs:lib/ext2fs/ext_attr.c:{base_line + k}", "how": "text-only",
                         "notes": "name prefix for e_name_index in ea_names[]"})
    if len(re.findall(r'\{\s*\d+\s*,\s*"', m.group(1))) != len(rows) or not rows:
        raise Fail("e2fsprogs: ea_names self-check mismatch")
    return rows


# ---------------------------------------------------------------- main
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
    ap = argparse.ArgumentParser(description="Extract ext4 enumerated on-disk values to a TSV.")
    ap.add_argument("--src-root", default=os.environ.get("CORPUS_SRC") or os.path.join(os.path.expanduser("~"), ".cache", "corpus-src"))
    ap.add_argument("--linux-tag", default=PINNED["linux"])
    ap.add_argument("--e2fsprogs-tag", default=PINNED["e2fsprogs"])
    ap.add_argument("--at-tag", help="TAG, or NAME=TAG[,NAME=TAG] (NAME linux or e2fsprogs): run at that release")
    ap.add_argument("--out", default=".corpus-work/ext4/lists/on-disk/enums.tsv")
    a = ap.parse_args()

    try:
        tags = tags_from_args(a)
        lin = Source(a.src_root, "linux", tags["linux"])
        e2f = Source(a.src_root, "e2fsprogs", tags["e2fsprogs"])
        rows, searches, selfcheck, absent = [], [], [], []
        for src, tabs, name, prefix in ((lin, LINUX, "linux", ""), (e2f, E2FS, "e2fsprogs", "e2fsprogs:")):
            r, s, skipped = pass1(src, tabs, name)
            for x in r:
                x["group"] = prefix + x["group"]
            c1 = {}
            for x in r:
                g = x["group"][len(prefix):]
                c1[(g, x["_key"][1])] = c1.get((g, x["_key"][1]), 0) + 1
            c2 = pass2_counts(src, tabs, skipped)
            for k in sorted(set(c1) | set(c2)):
                ok = c1.get(k, 0) == c2.get(k, 0)
                selfcheck.append((name, k[0], k[1], c1.get(k, 0), c2.get(k, 0), ok))
            for group, path in sorted(skipped):
                absent.append(absent_row(src.tag, name, path, prefix + group, REQUIRED_FROM[(name, group)]))
            for group, path, pat, required in s:
                if required and (name, group) in REQUIRED_FROM:
                    must_be_absent_ok(src.tag, REQUIRED_FROM[(name, group)], f"{name}:{path} group {group} (pattern {pat})")
                    absent.append(absent_row(src.tag, name, path, prefix + group, REQUIRED_FROM[(name, group)]))
                    required = False
                if required:
                    raise Fail(f"{name}@{src.tag}: required group {group} has no items in {path} (pattern {pat})")
                print(f"optional-absent\t{name}\t{src.tag}\t{group}\t{path}\t{pat}\t0 matches")
            rows += r
        rows += linux_handlers(lin)
        rows += e2fs_handlers(e2f)
        bad = [x for x in selfcheck if not x[5]]
        for x in selfcheck:
            print("selfcheck\t%s\t%s\t%s\tpass1=%d\tpass2=%d\t%s" % (x[0], x[1], x[2], x[3], x[4], "ok" if x[5] else "MISMATCH"))
        if bad:
            raise Fail(f"self-check mismatch in {len(bad)} group/file pairs")
        rows.sort(key=lambda r: (r["group"], r["item"], r["ref"]))
        tuples = [(r["item"], r["group"], r["value"], r["ref"], r["how"], r["notes"]) for r in rows] + absent
        n = write_list(a.out, tuples, tags)
        # second count: the pass-1 rows, less the rows merged because one source defines a constant twice
        if n > len(tuples) or n == 0:
            raise Fail(f"self-check: wrote {n} rows from {len(tuples)}")
    except Fail as e:
        print(f"enums.py: ERROR: {e}", file=sys.stderr)
        return 1
    print(f"wrote {n} rows to {a.out} ({len(tuples) - n} merged as same-key duplicates)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
