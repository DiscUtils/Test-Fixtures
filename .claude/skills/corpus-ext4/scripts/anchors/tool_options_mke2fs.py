#!/usr/bin/env python3
"""Anchor list: format-time options of mke2fs (e2fsprogs misc/mke2fs.c).

Run:   python tool_options_mke2fs.py --out .corpus-work/ext4/lists/recipe/tool-options-mke2fs.tsv
       [--src-root DIR] [--e2fsprogs-tag v1.47.4] [--linux-tag v7.3]
Needs: Python 3.8+ and git (git only when the tree <root>/e2fsprogs/<tag> is absent).
       No third-party packages: mke2fs.c is read with a comment/string-aware scanner
       (brace and parenthesis matching), so rows are marked `text-only`; the
       mke2fs.conf.in profile file is read with its own line parser (`parsed`).
Source root: --src-root, else $CORPUS_SRC, else ~/.cache/corpus-src.
--linux-tag is accepted for a uniform command line; this list reads only e2fsprogs.

The written list reshapes the rows to the vocabulary of the case records (see recipe_rows): mkfs.ext4|-O|bigalloc,
mke2fs.conf|<profile path>|<value>, mkfs.ext4|env|<NAME>.

Rows come from: misc/mke2fs.c (getopt string, option switch, parse_extended_opts,
ok_features, profile and getenv calls), lib/e2p/feature.c (feature names),
lib/e2p/ostype.c (creator OS names), lib/ext2fs/ext2_fs.h (feature mask values),
misc/mke2fs.conf.in (stanzas and defaults).

Output shape (all four recipe lists): header `item<TAB>group<TAB>value<TAB>key<TAB>ref<TAB>how<TAB>notes`; key is the full
item|group|value and unique in the list (rows that share a key are merged, the others' refs go to the notes, and each merge is
reported on stderr as "DUPLICATE KEY merged"). `--at-tag TAG` reruns at another tag (a v1.* tag is an e2fsprogs tag, any other a
linux tag; `linux=TAG,e2fsprogs=TAG` sets both) and overrides --linux-tag / --e2fsprogs-tag. Every input has a "required from"
tag (REQUIRED_FROM): before it a missing input gives one `not-present` row (empty ref, how `absent`), from it on a failure.

Exit status is non-zero (message on stderr, no output file written) when any
expected file, function, table or literal is missing, when a parse step does not
match what it expects, when the time limit (60 s per file, 600 s in total) is
exceeded, or when a self-check disagrees.
"""
import argparse
import os
import re
import subprocess
import sys
import time

PER_FILE_LIMIT = 60.0
TOTAL_LIMIT = 600.0
START = time.monotonic()


class Fail(Exception):
    pass


def check_time(label, t0):
    now = time.monotonic()
    if now - t0 > PER_FILE_LIMIT:
        raise Fail("time limit of %ds exceeded on %s" % (PER_FILE_LIMIT, label))
    if now - START > TOTAL_LIMIT:
        raise Fail("total time limit of %ds exceeded" % TOTAL_LIMIT)


# ---------------------------------------------------------------- source access
class Source:
    def __init__(self, root, name, tag):
        self.name, self.tag = name, tag
        self.tree = os.path.join(root, name, tag)
        self.git_dir = None
        if not os.path.isdir(self.tree):
            base = os.path.join(root, name)
            if not os.path.isdir(base):
                raise Fail("source root has no %s: %s" % (name, base))
            for sub in sorted(os.listdir(base)):
                if os.path.exists(os.path.join(base, sub, ".git")):
                    self.git_dir = os.path.join(base, sub)
                    break
            if self.git_dir is None:
                raise Fail("no tree %s and no git checkout under %s" % (self.tree, base))

    def exists(self, path):
        if self.git_dir is None:
            return os.path.isfile(os.path.join(self.tree, path))
        r = subprocess.run(["git", "-C", self.git_dir, "cat-file", "-e", "%s:%s" % (self.tag, path)],
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        return r.returncode == 0

    def read(self, path):
        if self.git_dir is None:
            p = os.path.join(self.tree, path)
            if not os.path.isfile(p):
                raise Fail("missing file %s at %s" % (path, self.tree))
            with open(p, "rb") as f:
                data = f.read()
        else:
            r = subprocess.run(["git", "-C", self.git_dir, "show", "%s:%s" % (self.tag, path)],
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            if r.returncode != 0:
                raise Fail("git show %s:%s failed: %s" % (self.tag, path, r.stderr.decode("utf-8", "replace").strip()))
            data = r.stdout
        return data.decode("utf-8", "replace").replace("\r\n", "\n")


# ---------------------------------------------------------------- C text helpers
def strip_comments(text):
    """Blank out comments (keeping newlines and offsets); keep string/char literals."""
    out = []
    i, n = 0, len(text)
    while i < n:
        c = text[i]
        if c == '"' or c == "'":
            q = c
            j = i + 1
            while j < n and text[j] != q:
                if text[j] == "\\":
                    j += 1
                if text[j] == "\n":
                    raise Fail("unterminated literal near offset %d" % i)
                j += 1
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


def match_close(text, open_idx):
    """Index of the bracket closing the one at open_idx (strings skipped)."""
    pairs = {"(": ")", "{": "}", "[": "]"}
    stack = [pairs[text[open_idx]]]
    i, n = open_idx + 1, len(text)
    while i < n:
        c = text[i]
        if c == '"' or c == "'":
            j = i + 1
            while j < n and text[j] != c:
                if text[j] == "\\":
                    j += 1
                j += 1
            i = j
        elif c in pairs:
            stack.append(pairs[c])
        elif c in ")}]":
            if c != stack[-1]:
                raise Fail("unbalanced bracket near offset %d" % i)
            stack.pop()
            if not stack:
                return i
        i += 1
    raise Fail("no closing bracket for offset %d" % open_idx)


def split_top(text):
    """Split on top-level commas."""
    parts, depth, cur, i, n = [], 0, [], 0, len(text)
    while i < n:
        c = text[i]
        if c == '"' or c == "'":
            j = i + 1
            while j < n and text[j] != c:
                if text[j] == "\\":
                    j += 1
                j += 1
            cur.append(text[i:j + 1])
            i = j + 1
            continue
        if c in "({[":
            depth += 1
        elif c in ")}]":
            depth -= 1
        if c == "," and depth == 0:
            parts.append("".join(cur).strip())
            cur = []
        else:
            cur.append(c)
        i += 1
    parts.append("".join(cur).strip())
    return parts


def line_of(text, idx):
    return text.count("\n", 0, idx) + 1


def lit(s):
    m = re.fullmatch(r'"((?:[^"\\]|\\.)*)"', s.strip())
    return m.group(1) if m else None


def one(pattern, text, what, flags=0):
    ms = list(re.finditer(pattern, text, flags))
    if len(ms) != 1:
        raise Fail("expected exactly one %s, found %d" % (what, len(ms)))
    return ms[0]


# ---------------------------------------------------------------- rows
rows = []   # (item, group, value, ref, how, notes)


def add(item, group, value, ref, how, notes=""):
    if value == "" or value is None:
        value = ""
    rows.append((item, group, value, ref, how, notes))


MK = "e2fsprogs:misc/mke2fs.c:"


def options(mk, mkc):
    t0 = time.monotonic()
    m = one(r'getopt\s*\(\s*argc\s*,\s*argv\s*,\s*((?:"[^"]*"\s*)+)\)', mk, "getopt call in mke2fs.c")
    optstr = "".join(re.findall(r'"([^"]*)"', m.group(1)))
    gl = line_of(mk, m.start())
    letters = {}
    i = 0
    while i < len(optstr):
        c = optstr[i]
        if not c.isalnum():
            raise Fail("unexpected character %r in getopt string" % c)
        takes = i + 1 < len(optstr) and optstr[i + 1] == ":"
        if c in letters:
            raise Fail("letter %s twice in getopt string" % c)
        letters[c] = takes
        i += 2 if takes else 1
    sw = mk.find("switch (c) {", m.end())
    if sw < 0:
        raise Fail("option switch after getopt not found")
    sw_open = mk.index("{", sw)
    sw_close = match_close(mk, sw_open)
    body = mk[sw_open:sw_close]
    cases = {}
    depth = 0
    i = 0
    while i < len(body):
        ch = body[i]
        if ch == '"' or ch == "'":
            if ch == "'" and depth == 1:
                pass
            j = i + 1
            while j < len(body) and body[j] != ch:
                if body[j] == "\\":
                    j += 1
                j += 1
            i = j + 1
            continue
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
        elif depth == 1 and body.startswith("case", i) and not body[i - 1].isalnum():
            cm = re.match(r"case\s+'(.)'\s*:", body[i:])
            if cm:
                cases[cm.group(1)] = line_of(mk, sw_open + i)
        i += 1
    # self-check 1: getopt letters vs case labels
    if set(letters) != set(cases):
        raise Fail("self-check: getopt letters %s vs case labels %s differ"
                   % (sorted(set(letters) ^ set(cases)), ""))
    for c in sorted(letters):
        add("mkfs.ext4:-" + c, "option", "arg" if letters[c] else "noarg",
            MK + str(cases[c]), "text-only",
            "getopt string at misc/mke2fs.c:%d" % gl)
    check_time("misc/mke2fs.c options", t0)
    return len(letters)


def extended(mk, mkc):
    t0 = time.monotonic()
    m = re.search(r"static\s+void\s+parse_extended_opts\s*\(", mkc)
    if not m:
        raise Fail("parse_extended_opts definition not found")
    po = mkc.index("(", m.start())
    pc = match_close(mkc, po)
    bo = mkc.index("{", pc)
    bc = match_close(mkc, bo)
    body = mkc[bo:bc]
    keys = []
    for km in re.finditer(r'strcmp\s*\(\s*token\s*,\s*"([^"]+)"\s*\)', body):
        keys.append((km.group(1), line_of(mkc, bo + km.start())))
    # self-check 2: second pass, line-oriented on the raw text of the same function
    first, last = line_of(mkc, bo), line_of(mkc, bc)
    raw_lines = mk.split("\n")[first - 1:last]
    second = []
    for ln in raw_lines:
        if "strcmp" in ln and "token" in ln:
            second.extend(re.findall(r'"([^"]+)"', ln))
    if sorted(k for k, _ in keys) != sorted(second):
        raise Fail("self-check: -E keys by regex pass %d vs line pass %d differ" % (len(keys), len(second)))
    if len(set(k for k, _ in keys)) != len(keys):
        raise Fail("duplicate -E key in parse_extended_opts")
    if not keys:
        raise Fail("no -E keys found")
    for k, ln in keys:
        add("mkfs.ext4:-E", "extended-option", k, MK + str(ln), "text-only",
            "tested by strcmp on token in parse_extended_opts")
    check_time("misc/mke2fs.c -E", t0)
    return len(keys)


def features(mk, mkc, feat_src, hdr):
    t0 = time.monotonic()
    m = re.search(r"static\s+__u32\s+ok_features\s*\[\s*3\s*\]\s*=\s*\{", mkc)
    if not m:
        raise Fail("ok_features[3] table not found in mke2fs.c")
    ob = mkc.index("{", m.start())
    cb = match_close(mkc, ob)
    ok_line = line_of(mkc, m.start())
    inner = mkc[ob + 1:cb]
    elems = [e for e in split_top(inner) if e.strip()]
    if len(elems) != 3:
        raise Fail("ok_features has %d elements, expected 3" % len(elems))
    # order check against the labels in the raw text
    raw_inner = mk[ob + 1:cb]
    pos = [raw_inner.find(lbl) for lbl in ("/* Compat */", "/* Incompat */", "/* R/O compat */")]
    if min(pos) < 0 or pos != sorted(pos):
        raise Fail("ok_features element labels (Compat, Incompat, R/O compat) not found in order")
    e2p_h = hdr["e2p.h"]
    types = {}
    for nm in ("E2P_FEATURE_COMPAT", "E2P_FEATURE_INCOMPAT", "E2P_FEATURE_RO_INCOMPAT"):
        dm = re.search(r"#define\s+%s\s+(\d+)" % nm, e2p_h)
        if not dm:
            raise Fail("%s not defined in lib/e2p/e2p.h" % nm)
        types[nm] = int(dm.group(1))
    if [types["E2P_FEATURE_COMPAT"], types["E2P_FEATURE_INCOMPAT"], types["E2P_FEATURE_RO_INCOMPAT"]] != [0, 1, 2]:
        raise Fail("E2P_FEATURE_* values are not 0,1,2")
    cls_name = {0: "compat", 1: "incompat", 2: "ro_compat"}
    ok = {0: set(), 1: set(), 2: set()}
    for t, e in enumerate(elems):
        ok[t] = set(re.findall(r"\b[A-Z][A-Z0-9_]+\b", re.sub(r"(?m)^[ \t]*#.*$", "", e)))
        if not ok[t]:
            raise Fail("ok_features element %d has no symbols" % t)
    # clear mask: e2p_edit_feature passes no clear mask, so the ok mask is used
    ft = hdr["feature.c"]
    ftc = strip_comments(ft)
    if not re.search(r"e2p_edit_feature2\s*\(\s*str\s*,\s*compat_array\s*,\s*ok_array\s*,\s*0\s*,\s*0\s*,\s*0\s*\)", ftc):
        raise Fail("e2p_edit_feature no longer passes a null clear mask to e2p_edit_feature2")
    if not re.search(r"if\s*\(\s*!clear_ok_array\s*\)\s*clear_ok_array\s*=\s*ok_array\s*;", ftc):
        raise Fail("e2p_edit_feature2 no longer defaults clear_ok_array to ok_array")
    if not re.search(r"e2p_edit_feature\s*\(\s*str\s*,\s*compat_array\s*,\s*ok_features\s*\)", mkc):
        raise Fail("mke2fs.c no longer calls e2p_edit_feature(str, compat_array, ok_features)")
    # feature_list
    fm = re.search(r"static\s+struct\s+feature\s+feature_list\s*\[\s*\]\s*=\s*\{", ftc)
    if not fm:
        raise Fail("feature_list not found in feature.c")
    fob = ftc.index("{", fm.start())
    fcb = match_close(ftc, fob)
    entries = []
    for em in re.finditer(r"\{\s*(E2P_FEATURE_\w+)\s*,\s*(\w+)\s*,\s*\"([^\"]+)\"\s*\}", ftc[fob + 1:fcb]):
        if em.group(1) not in types:
            raise Fail("unknown feature type %s" % em.group(1))
        entries.append((types[em.group(1)], em.group(2), em.group(3), line_of(ftc, fob + 1 + em.start(3))))
    if not entries:
        raise Fail("no entries in feature_list")
    masks = {}
    for dm in re.finditer(r"^#\s*define\s+(\w+)\s+(0x[0-9A-Fa-f]+|\d+)\b", hdr["ext2_fs.h"], re.M):
        masks[dm.group(1)] = dm.group(2)
    found = set()
    out = []
    for t, sym, name, ln in entries:
        if sym in ok[t]:
            if sym not in masks:
                raise Fail("mask %s not defined in lib/ext2fs/ext2_fs.h" % sym)
            found.add((t, sym))
            out.append((t, sym, name, ln))
    for t in ok:
        for sym in ok[t]:
            if (t, sym) not in found:
                raise Fail("ok_features symbol %s has no name in feature_list" % sym)
    # self-check 3: independent line pass over raw feature.c
    names2 = set()
    lines = ft.split("\n")
    for i, ln in enumerate(lines):
        pm = re.search(r"\{?\s*E2P_FEATURE_(\w+)\s*,\s*(\w+)\s*,", ln)
        if not pm:
            continue
        t = {"COMPAT": 0, "INCOMPAT": 1, "RO_INCOMPAT": 2}.get(pm.group(1))
        if t is None:
            raise Fail("self-check: unknown feature type in line %d" % (i + 1))
        nm = re.search(r'"([^"]+)"', ln[pm.end():]) or re.search(r'"([^"]+)"', lines[i + 1])
        if nm is None:
            raise Fail("self-check: no name after feature_list line %d" % (i + 1))
        if pm.group(2) in ok[t]:
            names2.add((t, pm.group(2), nm.group(1)))
    # the raw pass also sees jrnl_feature_list lines, which use E2P_FEATURE_* too
    # only for ok-mask symbols; an ok symbol in the journal list would show as extra
    names1 = set((t, s, n) for t, s, n, _ in out)
    if not names2 >= names1 or len(names2 - names1) != 0:
        raise Fail("self-check: -O names differ between the table pass and the line pass: %s"
                   % sorted(names1 ^ names2))
    for t, sym, name, ln in out:
        add("mkfs.ext4:-O", "feature:ok_features", name, "e2fsprogs:lib/e2p/feature.c:%d" % ln, "text-only",
            "class=%s; mask=%s (%s); accepted for set and clear: ok_features at misc/mke2fs.c:%d, "
            "no separate clear_ok_features (lib/e2p/feature.c e2p_edit_feature2 uses ok_array)"
            % (cls_name[t], sym, masks[sym], ok_line))
    check_time("features", t0)
    return len(out), ok


def creator_os(hdr):
    t0 = time.monotonic()
    t = hdr["ostype.c"]
    tc = strip_comments(t)
    m = re.search(r"(?:static\s+)?const\s+char\s*\*\s*os_tab\s*\[\s*\]\s*=\s*\{", tc)
    if not m:
        raise Fail("os_tab not found in lib/e2p/ostype.c")
    ob = tc.index("{", m.start())
    cb = match_close(tc, ob)
    names = []
    for sm in re.finditer(r'"([^"]+)"', tc[ob:cb]):
        names.append((sm.group(1), line_of(tc, ob + sm.start())))
    seg = t[t.find("os_tab"):t.find("0 };")]
    n2 = len(re.findall(r'"[A-Za-z]+"', seg))
    if n2 != len(names):
        raise Fail("self-check: os_tab names %d vs line pass %d" % (len(names), n2))
    for idx, (nm, ln) in enumerate(names):
        add("mkfs.ext4:-o", "creator-os", nm, "e2fsprogs:lib/e2p/ostype.c:%d" % ln, "text-only",
            "os_tab index %d; e2p_string2os compares with strcasecmp" % idx)
    check_time("ostype.c", t0)
    return len(names)


CALLS = ("get_string_from_profile", "get_int_from_profile", "get_uint_from_profile",
         "get_double_from_profile", "get_bool_from_profile",
         "profile_get_string", "profile_get_integer", "profile_get_uint",
         "profile_get_double", "profile_get_boolean")


def conf_keys_env(mk, mkc):
    t0 = time.monotonic()
    # definitions of the helpers: skip calls inside their bodies
    skip = []
    defs = 0
    pat = re.compile(r"\b(%s)\s*\(" % "|".join(CALLS))
    calls = []
    for m in pat.finditer(mkc):
        po = mkc.index("(", m.start())
        pc = match_close(mkc, po)
        prev = mkc[:m.start()].rstrip()
        pw = re.search(r"(\w+|\*|.)$", prev)
        prevtok = pw.group(1) if pw else ""
        is_def = prevtok in ("char", "int", "double", "unsigned", "static", "void", "*")
        if is_def:
            defs += 1
            rest = mkc[pc + 1:].lstrip()
            if rest.startswith("{"):
                bo = mkc.index("{", pc)
                skip.append((bo, match_close(mkc, bo)))
            continue
        calls.append((m.group(1), po, pc, m.start()))
    if defs < 3:
        raise Fail("found %d definitions or prototypes of the profile helpers, expected at least 3" % defs)
    seen = {}
    ncall = 0
    for fn, po, pc, st in calls:
        if any(a <= st <= b for a, b in skip):
            continue
        ncall += 1
        args = split_top(mkc[po + 1:pc])
        ln = line_of(mkc, st)
        if fn.endswith("_from_profile"):
            if len(args) != 3:
                raise Fail("%s call at line %d has %d arguments" % (fn, ln, len(args)))
            key = lit(args[1])
            if key is None:
                raise Fail("non-literal key in %s call at misc/mke2fs.c:%d" % (fn, ln))
            default = " ".join(args[2].split())
            item = "mke2fs.conf:" + key
            notes = "%s; read as defaults.%s and, per fs type, fs_types.<type>.%s" % (fn, key, key)
        else:
            if len(args) != 6:
                raise Fail("%s call at line %d has %d arguments" % (fn, ln, len(args)))
            a1 = lit(args[1])
            if a1 is None:
                raise Fail("non-literal section in %s call at misc/mke2fs.c:%d" % (fn, ln))
            a2 = lit(args[2])
            a3 = None if args[3] in ("0", "NULL") else lit(args[3])
            if args[3] not in ("0", "NULL") and a3 is None:
                raise Fail("non-literal name in %s call at misc/mke2fs.c:%d" % (fn, ln))
            parts = [a1, a2 if a2 is not None else "*"] + ([a3] if a3 is not None else [])
            if a2 is None and a3 is None:
                raise Fail("profile call at line %d has a variable key and no literal name" % ln)
            default = " ".join(args[4].split())
            item = "mke2fs.conf:" + ".".join(parts)
            notes = "%s; direct profile lookup%s" % (fn, "; * stands for %s" % " ".join(args[2].split()) if a2 is None else "")
        k = (item, default)
        if k in seen:
            seen[k][1].append(ln)
        else:
            seen[k] = [ln, [], notes]
    if ncall == 0:
        raise Fail("no profile calls found in mke2fs.c")
    for (item, default), (ln, more, notes) in seen.items():
        if more:
            notes += "; also at lines " + ",".join(str(x) for x in more)
        add(item, "conf-key", default, MK + str(ln), "text-only", notes)
    # self-check: every literal key string passed to a get_*_from_profile call occurs in the rows
    nkeys_text = set(re.findall(r'_from_profile\s*\(\s*fs_types\s*,\s*"([^"]+)"', mk))
    nkeys_rows = set(i[len("mke2fs.conf:"):] for (i, _d) in seen if "." not in i[len("mke2fs.conf:"):])
    if nkeys_text - nkeys_rows:
        raise Fail("self-check: helper keys missing from rows: %s" % sorted(nkeys_text - nkeys_rows))
    nconf = len(seen)
    # environment
    envs = {}
    total = 0
    for gm in re.finditer(r"\bgetenv\s*\(([^)]*)\)", mkc):
        total += 1
        v = lit(gm.group(1))
        if v is None:
            raise Fail("non-literal getenv at misc/mke2fs.c:%d" % line_of(mkc, gm.start()))
        envs.setdefault(v, []).append(line_of(mkc, gm.start()))
    if total != len(re.findall(r'getenv\s*\(\s*"', mk)):
        raise Fail("self-check: getenv count differs between passes")
    if not envs:
        raise Fail("no getenv calls found in mke2fs.c")
    for name, lns in envs.items():
        add("env:" + name, "env", name, MK + str(lns[0]), "text-only",
            "getenv in mke2fs.c" + ("; also at lines " + ",".join(map(str, lns[1:])) if len(lns) > 1 else ""))
    check_time("conf keys and env", t0)
    return nconf, len(envs)


CONF = "e2fsprogs:misc/mke2fs.conf.in:"


def conf_in(conf, mk):
    t0 = time.monotonic()
    section = None
    stanza = None
    stanzas = []     # (name, line)
    kv = []          # (group, key, value, line)
    for n, raw in enumerate(conf.split("\n"), 1):
        s = raw.strip()
        if not s or s.startswith("#") or s.startswith(";"):
            continue
        sm = re.fullmatch(r"\[(\w+)\]", s)
        if sm:
            section, stanza = sm.group(1), None
            continue
        if section is None:
            raise Fail("line %d outside any section" % n)
        if s == "}":
            if stanza is None:
                raise Fail("stray } at line %d" % n)
            stanza = None
            continue
        km = re.fullmatch(r"(\S+)\s*=\s*(.*)", s)
        if not km:
            raise Fail("unparsed line %d in mke2fs.conf.in: %r" % (n, s))
        k, v = km.group(1), km.group(2).strip()
        if v == "{":
            if section != "fs_types" or stanza is not None:
                raise Fail("unexpected stanza at line %d" % n)
            stanza = k
            stanzas.append((k, n))
            continue
        if section == "defaults":
            kv.append(("mke2fs.conf.in:defaults", k, v, n))
        elif section == "fs_types" and stanza is not None:
            kv.append(("mke2fs.conf.in:" + stanza, k, v, n))
        else:
            kv.append(("mke2fs.conf.in:" + section, k, v, n))
    if stanza is not None:
        raise Fail("unterminated stanza %s" % stanza)
    if not stanzas or not kv:
        raise Fail("mke2fs.conf.in yielded no stanzas or settings")
    STANZAS.update(name for name, _ in stanzas)
    # self-check: independent count of assignment lines and of stanza openers
    lines = [l.strip() for l in conf.split("\n") if l.strip() and not l.strip().startswith("#")]
    openers = sum(1 for l in lines if re.fullmatch(r"\S+\s*=\s*\{", l))
    assigns = sum(1 for l in lines if re.fullmatch(r"\S+\s*=\s*[^{\s].*", l))
    if openers != len(stanzas) or assigns != len(kv):
        raise Fail("self-check: mke2fs.conf.in stanzas %d/%d or settings %d/%d" % (len(stanzas), openers, len(kv), assigns))
    for g, k, v, n in kv:
        add(k, g, v, CONF + str(n), "parsed", "")
    # -t / -T
    ext2_ln = None
    for m in re.finditer(r'ext_type\s*=\s*"ext2"', mk):
        ext2_ln = line_of(mk, m.start())
        break
    if ext2_ln is None:
        raise Fail('ext_type = "ext2" not found in mke2fs.c')
    add("mkfs.ext4:-t", "mke2fs.conf", "ext2", MK + str(ext2_ln), "text-only",
        "no fs_types stanza in mke2fs.conf.in; type named in mke2fs.c")
    nt = 1
    nT = 0
    for name, n in stanzas:
        if re.fullmatch(r"ext[234]", name):
            add("mkfs.ext4:-t", "mke2fs.conf", name, CONF + str(n), "parsed", "fs_types stanza")
            nt += 1
        else:
            add("mkfs.ext4:-T", "mke2fs.conf", name, CONF + str(n), "parsed", "fs_types stanza used as usage type")
            nT += 1
    check_time("mke2fs.conf.in", t0)
    return len(stanzas), len(kv), nt, nT


# ---------------------------------------------------------------- recipe-list output (shared by the four recipe extractors)
# Every recipe list has the header RECIPE_HEADER; `key` is the full item|group|value and is unique in the list. Rows that share
# a key are merged into one (the first ref stays, the others go to the notes as "also at ...") and counted on stderr.
RECIPE_HEADER = "item\tgroup\tvalue\tkey\tref\thow\tnotes"


def tag_tuple(tag):
    """Version tuple of a tag (v2.6.28 -> (2, 6, 28), v1.47.4 -> (1, 47, 4)); fails on a tag with no number."""
    nums = re.findall(r"\d+", tag)
    if not nums:
        raise ValueError("cannot read a version from tag %r" % tag)
    return tuple(int(n) for n in nums)


def required_at(tag, since):
    """True when an input that is required from tag `since` on is required at `tag`."""
    return tag_tuple(tag) >= tag_tuple(since)


def absent_row(path, tag, since):
    """The one row an input gives before the tag it is required from (instead of a failure); ref is empty on purpose."""
    return (path, "not-present", tag, "", "absent", "input required from %s; not present at %s" % (since, tag))


def resolve_at_tag(spec, linux_tag, e2fsprogs_tag):
    """--at-tag SPEC: `TAG` (a v1.* tag is an e2fsprogs tag, any other a linux tag) or `linux=TAG,e2fsprogs=TAG`."""
    for part in [p.strip() for p in spec.split(",") if p.strip()]:
        name, eq, tag = part.partition("=")
        if not eq:
            name, tag = ("e2fsprogs" if re.match(r"v1\.\d", part) else "linux"), part
        if name == "linux":
            linux_tag = tag
        elif name == "e2fsprogs":
            e2fsprogs_tag = tag
        else:
            raise ValueError("--at-tag: unknown source %r (linux or e2fsprogs)" % name)
    return linux_tag, e2fsprogs_tag


def write_recipe_tsv(path, rows):
    """rows: (item, group, value, ref, how, notes) tuples. Writes the list sorted by key and re-reads it as a self-check.
    Returns (row count, [(key, [refs])] of the keys that were merged)."""
    merged = {}
    for item, group, value, ref, how, notes in rows:
        for cell in (item, group, value, ref, how, notes):
            if "\t" in cell or "\n" in cell or "\r" in cell:
                raise ValueError("tab or line break in a cell: %r" % (cell,))
        key = "%s|%s|%s" % (item, group, value)
        merged.setdefault(key, []).append((ref, item, group, value, how, notes))
    out, dups = [], []
    for key in sorted(merged):
        group_rows = sorted(merged[key])
        ref, item, group, value, how, notes = group_rows[0]
        if len(group_rows) > 1:
            more = [r[0] for r in group_rows[1:] if r[0] and r[0] != ref]
            dups.append((key, [ref] + more))
            if more:
                notes = (notes + "; " if notes else "") + "also at " + ", ".join(more)
        out.append("\t".join((item, group, value, key, ref, how, notes)))
    tmp = path + ".tmp"
    d = os.path.dirname(os.path.abspath(path))
    os.makedirs(d, exist_ok=True)
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        f.write(RECIPE_HEADER + "\n" + "\n".join(out) + "\n")
    # self-check of the written file: header, 7 cells, key == item|group|value, keys unique, count
    with open(tmp, encoding="utf-8", newline="") as f:
        lines = f.read().split("\n")
    if lines[-1] != "" or lines[0] != RECIPE_HEADER or len(lines) - 2 != len(merged):
        raise ValueError("self-check: the written list does not have the header and %d rows" % len(merged))
    seen = set()
    for ln in lines[1:-1]:
        c = ln.split("\t")
        if len(c) != 7 or c[3] != "|".join(c[:3]) or c[3] in seen:
            raise ValueError("self-check: bad or duplicate row %r" % ln[:80])
        seen.add(c[3])
    os.replace(tmp, path)
    return len(out), dups


def report_dups(dups):
    for key, refs in dups:
        print("DUPLICATE KEY merged: %s (%s)" % (key, ", ".join(refs)), file=sys.stderr)
    print("duplicate keys merged: %d" % len(dups), file=sys.stderr)



# input -> tag from which it is required (first e2fsprogs release that has it; probed with git cat-file). Before that tag a
# missing input gives one not-present row; from it on a missing input is a failure.
REQUIRED_FROM = {
    "misc/mke2fs.c": "v1.40", "lib/e2p/e2p.h": "v1.40", "lib/e2p/feature.c": "v1.40", "lib/ext2fs/ext2_fs.h": "v1.40",
    "lib/e2p/ostype.c": "v1.40", "misc/mke2fs.conf.in": "v1.42.2",
}
STANZAS = set()   # fs_types stanza names of mke2fs.conf.in, set by conf_in


def recipe_rows(rows):
    """Reshape the extracted rows to the item|group|value vocabulary of the case records (`mkfs.ext4:-O` + `bigalloc` is
    mkfs.ext4|-O|bigalloc); the getopt letter rows carry an empty value, the argument kind goes to the notes."""
    out = []
    for item, group, value, ref, how, notes in rows:
        def n(extra):
            return extra + ("; " + notes if notes else "")
        if group == "option":
            tool, opt = item.split(":", 1)
            out.append((tool, opt, "", ref, how, n("takes an argument" if value == "arg" else "takes no argument")))
        elif group in ("extended-option", "feature:ok_features", "creator-os", "mke2fs.conf"):
            tool, opt = item.split(":", 1)
            out.append((tool, opt, value, ref, how, notes))
        elif group == "conf-key":
            tool, key = item.split(":", 1)
            out.append((tool, key, "", ref, how, n("default %s" % value)))
        elif group == "env":
            out.append(("mkfs.ext4", "env", value, ref, how, notes))
        elif group.startswith("mke2fs.conf.in:"):
            sec = group[len("mke2fs.conf.in:"):]
            if sec == "defaults":
                path = "defaults." + item
            elif sec in STANZAS:
                path = "fs_types.%s.%s" % (sec, item)
            else:
                path = "%s.%s" % (sec, item)   # a section other than defaults and fs_types (e.g. [options] in newer files)
            out.append(("mke2fs.conf", path, value, ref, how, n("shipped in misc/mke2fs.conf.in")))
        else:
            raise Fail("row with a group this list does not reshape: %r" % ((item, group, value),))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--src-root", default=os.environ.get("CORPUS_SRC") or os.path.join(os.path.expanduser("~"), ".cache", "corpus-src"))
    ap.add_argument("--linux-tag", default="v7.3")
    ap.add_argument("--e2fsprogs-tag", default="v1.47.4")
    ap.add_argument("--at-tag", default=None,
                    help="run at this e2fsprogs tag (a v1.* tag, or e2fsprogs=TAG); overrides --e2fsprogs-tag")
    ap.add_argument("--out", default=".corpus-work/ext4/lists/recipe/tool-options-mke2fs.tsv")
    a = ap.parse_args()
    if a.at_tag:
        try:
            _, a.e2fsprogs_tag = resolve_at_tag(a.at_tag, a.linux_tag, a.e2fsprogs_tag)
        except ValueError as e:
            raise Fail(str(e))
    src = Source(a.src_root, "e2fsprogs", a.e2fsprogs_tag)
    absent = []

    def need(path):
        try:
            return src.read(path)
        except Fail:
            since = REQUIRED_FROM[path]
            if required_at(a.e2fsprogs_tag, since):
                raise Fail("missing input %s (required from %s) at %s" % (path, since, a.e2fsprogs_tag))
            print("NOTE: input %s is not present at %s (required from %s): one not-present row" % (path, a.e2fsprogs_tag, since),
                  file=sys.stderr)
            absent.append(absent_row("e2fsprogs:" + path, a.e2fsprogs_tag, since))
            return None
    mk = need("misc/mke2fs.c")
    hdr = {"e2p.h": need("lib/e2p/e2p.h"), "feature.c": need("lib/e2p/feature.c"),
           "ext2_fs.h": need("lib/ext2fs/ext2_fs.h"), "ostype.c": need("lib/e2p/ostype.c")}
    if absent:
        # an input of the option tables does not exist yet at this tag: nothing to extract
        n_rows, dups = write_recipe_tsv(a.out, absent)
        report_dups(dups)
        print("self-check passed; %d rows (not-present only)" % n_rows, file=sys.stderr)
        return
    mkc = strip_comments(mk)
    global CONF
    conf = None
    for cname in ("mke2fs.conf.in", "mke2fs.conf"):
        if src.exists("misc/" + cname):
            conf = src.read("misc/" + cname)
            CONF = "e2fsprogs:misc/%s:" % cname
            if cname != "mke2fs.conf.in":
                print("NOTE: misc/mke2fs.conf.in is not present at %s; reading misc/%s" % (a.e2fsprogs_tag, cname), file=sys.stderr)
            break
    if conf is None:
        since = REQUIRED_FROM["misc/mke2fs.conf.in"]
        if required_at(a.e2fsprogs_tag, since):
            raise Fail("missing input misc/mke2fs.conf.in (required from %s) at %s" % (since, a.e2fsprogs_tag))
        print("NOTE: input misc/mke2fs.conf.in is not present at %s (required from %s): one not-present row" % (a.e2fsprogs_tag, since),
              file=sys.stderr)
        absent.append(absent_row("e2fsprogs:misc/mke2fs.conf.in", a.e2fsprogs_tag, since))
    counts = {}
    counts["option"] = options(mk, mkc)
    counts["extended-option"] = extended(mk, mkc)
    counts["-O"], _ = features(mk, mkc, None, hdr)
    counts["creator-os"] = creator_os(hdr)
    counts["conf-key"], counts["env"] = conf_keys_env(mk, mkc)
    if conf is not None:
        counts["stanzas"], counts["conf.in settings"], counts["-t"], counts["-T"] = conf_in(conf, mk)
    rows.sort(key=lambda r: (r[1], r[0], r[2]))
    for r in rows:
        for f in r:
            if "\t" in f or "\n" in f:
                raise Fail("tab or newline in a field: %r" % (r,))
    if len(set(rows)) != len(rows):
        raise Fail("duplicate rows")
    try:
        n_rows, dups = write_recipe_tsv(a.out, recipe_rows(rows) + absent)
    except ValueError as e:
        raise Fail(str(e))
    report_dups(dups)
    print("self-check passed; %d rows (%d extracted, %d keys merged)" % (n_rows, len(rows), len(dups)), file=sys.stderr)
    for k in sorted(counts):
        print("  %s: %d" % (k, counts[k]), file=sys.stderr)


if __name__ == "__main__":
    try:
        main()
    except Fail as e:
        print("FAIL: %s" % e, file=sys.stderr)
        sys.exit(2)
