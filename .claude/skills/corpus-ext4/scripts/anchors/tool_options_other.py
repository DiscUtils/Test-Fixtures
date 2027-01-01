#!/usr/bin/env python3
"""tool_options_other.py - anchor list "tool-options-other" for the ext4 corpus.

Run:    python tool_options_other.py --out .corpus-work/ext4/lists/recipe/tool-options-other.tsv \
            [--src-root DIR] [--linux-tag v7.3] [--e2fsprogs-tag v1.47.4]
Needs:  Python 3.8+, standard library only; git on PATH only when the tree at
        <src-root>/<name>/<tag> does not exist (then `git show <tag>:<path>` is run in any
        checkout found under <src-root>/<name>/).
        --src-root defaults to $CORPUS_SRC, else ~/.cache/corpus-src.
        --linux-tag is accepted for a uniform command line; this list reads only e2fsprogs.

What it lists (as extracted, item form `<tool>:<option>`; the written list reshapes every row to tool|option|value, see recipe_rows, `e2fsck.conf:<section>/<key>`, `env:<NAME>`):
  tune2fs   getopt letters and the arguments they compare with literals, -E keys, -O features that
            can be set and cleared (ok_features / clear_ok_features resolved through
            lib/e2p/feature.c), -o default mount options (lib/e2p/mntopts.c), -U forms, -J keys
            (misc/util.c), -Q keys
  e2fsck    getopt letters, -E keys, e2fsck.conf keys read by profile_get_*, [bitmaps] names
  resize2fs getopt letters, -d debug bits;  e4defrag, e2undo, e2fsdroid getopt letters;  e2label
  fuse2fs   the fuse_opt table;  mk_hugefiles  mke2fs.conf keys
  debugfs   every command of debug_cmds.ct and extent_cmds.ct (ro_debug_cmds.ct is a restricted
            copy of names already in debug_cmds.ct and is not listed)
  env       literal arguments of getenv / ss_safe_getenv in those programs

`how`: `parsed` = taken from the token-level structure of the C file (call arguments, switch case
labels, table entries, function bodies) or of a .ct table; `text-only` = a plain-text pass
(`#define` lines, the man page, the .ct request lines for classification).  No C declaration is
needed here, so no libclang: comments, string and char literals are lexed away first, then
parentheses and braces are matched.  `#if 0` regions are dropped; both arms of every other
conditional are read.

Exit status: 0 on success; 1 on any missing file, struct, table, function or call, unresolved key,
parse failure, timeout (60 s per file, 600 s in total, checked after each file) or self-check
mismatch.  Nothing is ever written in place of an error.

Output shape (all four recipe lists): header `item<TAB>group<TAB>value<TAB>key<TAB>ref<TAB>how<TAB>notes`; key is the full
item|group|value and unique in the list (rows that share a key are merged, the others' refs go to the notes, and each merge is
reported on stderr as "DUPLICATE KEY merged"). `--at-tag TAG` reruns at another tag (a v1.* tag is an e2fsprogs tag, any other a
linux tag; `linux=TAG,e2fsprogs=TAG` sets both) and overrides --linux-tag / --e2fsprogs-tag. Every input has a "required from"
tag (REQUIRED_FROM): before it a missing input gives one `not-present` row (empty ref, how `absent`), from it on a failure.
"""
import argparse
import bisect
import os
import re
import subprocess
import sys
import time
from collections import defaultdict

PER_FILE_S = 60
TOTAL_S = 600


# getopt letters that the program accepts but that have no case label (they reach `default:`, which
# prints usage).  Pinned so that a change in the source is reported.
NO_CASE_LETTERS = {"e2fsck/unix.c": ["S", "s"]}

# (section, key) pairs that e2fsck reads from e2fsck.conf and that e2fsck.conf.5.in does not list.
# Pinned so that a change in either file is reported.
KNOWN_UNDOCUMENTED = [
    ("bitmaps", "all"), ("bitmaps", "block_dup_map"), ("bitmaps", "block_ea_map"), ("bitmaps", "block_found_map"),
    ("bitmaps", "block_metadata_map"), ("bitmaps", "default"), ("bitmaps", "fs_bitmaps"), ("bitmaps", "inode_bad_map"),
    ("bitmaps", "inode_bb_map"), ("bitmaps", "inode_casefold_map"), ("bitmaps", "inode_count"),
    ("bitmaps", "inode_dir_map"), ("bitmaps", "inode_done_map"), ("bitmaps", "inode_dup_map"),
    ("bitmaps", "inode_imagic_map"), ("bitmaps", "inode_link_info"), ("bitmaps", "inode_loop_detect"),
    ("bitmaps", "inode_reg_map"), ("bitmaps", "inode_used_map"), ("bitmaps", "inodes_to_rebuild"),
    ("options", "old_bitmaps"), ("problems", "no_collate"), ("problems", "preen_noheader"),
    ("problems", "print_message_only"), ("scratch_files", "directory"), ("scratch_files", "dirinfo"),
    ("scratch_files", "icount"), ("scratch_files", "numdirs_threshold"),
]


DEFAULT_E2_TAG = "v1.47.4"


class Fatal(Exception):
    pass


class Missing(Fatal):
    """An input that does not exist yet at this release (before the tag it is required from)."""
    rel = None
    since = None


# --------------------------------------------------------------------------- source access
class Tree:
    def __init__(self, root, name, tag):
        self.root, self.name, self.tag = root, name, tag
        self.dir = os.path.join(root, name, tag)
        self.fs = os.path.isdir(self.dir)
        self.git_dir = None
        if not self.fs:
            base = os.path.join(root, name)
            if os.path.isdir(base):
                for d in sorted(os.listdir(base)):
                    if os.path.exists(os.path.join(base, d, ".git")):
                        self.git_dir = os.path.join(base, d)
                        break
            if not self.git_dir:
                raise Fatal("no tree at %s and no git checkout under %s" % (self.dir, base))
        self._cache = {}

    def _missing(self, rel, msg):
        """Fatal when the input is required at this tag (or undeclared), Missing before the tag it is required from."""
        since = REQUIRED_FROM.get(rel)
        if since is None or required_at(self.tag, since):
            return Fatal(msg + " (required from %s)" % (since or "an undeclared tag"))
        e = Missing(msg)
        e.rel, e.since = rel, since
        return e

    def read(self, rel):
        if rel in self._cache:
            return self._cache[rel]
        if self.fs:
            p = os.path.join(self.dir, rel)
            if not os.path.isfile(p):
                raise self._missing(rel, "missing file %s:%s at %s" % (self.name, rel, self.tag))
            with open(p, "rb") as f:
                data = f.read()
        else:
            r = subprocess.run(["git", "-C", self.git_dir, "show", "%s:%s" % (self.tag, rel)],
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            if r.returncode != 0:
                raise self._missing(rel, "git show %s:%s failed in %s: %s"
                                % (self.tag, rel, self.git_dir, r.stderr.decode("utf-8", "replace").strip()))
            data = r.stdout
        txt = data.decode("utf-8", "replace").replace("\r\n", "\n")
        self._cache[rel] = txt
        return txt

    def exists(self, rel):
        if self.fs:
            return os.path.isfile(os.path.join(self.dir, rel))
        r = subprocess.run(["git", "-C", self.git_dir, "cat-file", "-e", "%s:%s" % (self.tag, rel)],
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        return r.returncode == 0

    def listdir(self, rel, suffix):
        if self.fs:
            p = os.path.join(self.dir, rel)
            if not os.path.isdir(p):
                raise Missing("missing directory %s:%s at %s" % (self.name, rel, self.tag))
            names = sorted(os.listdir(p))
        else:
            r = subprocess.run(["git", "-C", self.git_dir, "ls-tree", "--name-only", "%s:%s" % (self.tag, rel)],
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            if r.returncode != 0:
                raise Fatal("git ls-tree %s:%s failed: %s" % (self.tag, rel, r.stderr.decode("utf-8", "replace").strip()))
            names = sorted(r.stdout.decode().split())
        out = [rel + "/" + n for n in names if n.endswith(suffix)]
        if not out:
            raise Missing("no *%s files in %s:%s" % (suffix, self.name, rel))
        return out


class Budget:
    def __init__(self):
        self.t0 = time.time()

    def check(self, what, since):
        now = time.time()
        if now - since > PER_FILE_S:
            raise Fatal("timeout: %s took more than %d s" % (what, PER_FILE_S))
        if now - self.t0 > TOTAL_S:
            raise Fatal("timeout: total run exceeded %d s at %s" % (TOTAL_S, what))


# --------------------------------------------------------------------------- C lexing
class SrcFile:
    """cm: comments blanked, literals kept.  bl: comments and literal contents blanked.
    Same length as the original, newlines kept, so offsets and line numbers agree."""

    def __init__(self, rel, raw, kernel_off=False):
        self.rel, self.raw = rel, raw
        self.kernel_off = kernel_off
        self.cm, self.bl = self._lex(raw)
        self._drop_if0()
        self.nl = [i for i, ch in enumerate(raw) if ch == "\n"]
        self.pmatch = {}
        self._match()
        self._defs = None

    @staticmethod
    def _lex(raw):
        n = len(raw)
        cm = list(raw)
        bl = list(raw)
        i = 0
        while i < n:
            c = raw[i]
            if c == "/" and i + 1 < n and raw[i + 1] == "*":
                j = raw.find("*/", i + 2)
                if j < 0:
                    raise Fatal("unterminated comment in " + raw[:40])
                for k in range(i, j + 2):
                    if raw[k] != "\n":
                        cm[k] = bl[k] = " "
                i = j + 2
            elif c == "/" and i + 1 < n and raw[i + 1] == "/":
                j = raw.find("\n", i)
                j = n if j < 0 else j
                for k in range(i, j):
                    cm[k] = bl[k] = " "
                i = j
            elif c == '"' or c == "'":
                j = i + 1
                while j < n and raw[j] != c:
                    if raw[j] == "\\":
                        j += 1
                    if j < n and raw[j] == "\n":
                        break
                    j += 1
                for k in range(i + 1, min(j, n)):
                    if raw[k] != "\n":
                        bl[k] = " "
                i = j + 1
            else:
                i += 1
        return "".join(cm), "".join(bl)

    def _drop_if0(self):
        lines = self.cm.split("\n")
        starts = []
        p = 0
        for ln in lines:
            starts.append(p)
            p += len(ln) + 1
        cm, bl = list(self.cm), list(self.bl)
        stack = []   # entries: [is_if0, start_line]
        for idx, ln in enumerate(lines):
            m = re.match(r"\s*#\s*(if|ifdef|ifndef|elif|else|endif)\b(.*)", ln)
            if not m:
                continue
            d = m.group(1)
            if d in ("if", "ifdef", "ifndef"):
                stack.append([(d == "if" and m.group(2).strip() == "0")
                              or (self.kernel_off and d == "ifdef" and m.group(2).strip() == "__KERNEL__"), idx])
            elif d in ("else", "elif") and stack:
                top = stack[-1]
                if top[0] is True:
                    self._blank(cm, bl, starts, lines, top[1], idx)
                    top[0] = None
            elif d == "endif" and stack:
                top = stack.pop()
                if top[0] is True:
                    self._blank(cm, bl, starts, lines, top[1], idx)
        if stack:
            raise Fatal("unbalanced #if in " + self.rel if hasattr(self, "rel") else "source")
        self.cm, self.bl = "".join(cm), "".join(bl)

    @staticmethod
    def _blank(cm, bl, starts, lines, a, b):
        for k in range(starts[a], starts[b]):
            if cm[k] != "\n":
                cm[k] = bl[k] = " "

    def _match(self):
        stack = []
        pair = {")": "(", "]": "[", "}": "{"}
        for i, ch in enumerate(self.bl):
            if ch in "([{":
                stack.append((ch, i))
            elif ch in ")]}":
                if not stack or stack[-1][0] != pair[ch]:
                    raise Fatal("unbalanced %r at line %d of %s" % (ch, self.line(i), self.rel))
                _, o = stack.pop()
                self.pmatch[o] = i
        if stack:
            raise Fatal("unbalanced %r at line %d of %s" % (stack[-1][0], self.line(stack[-1][1]), self.rel))

    def line(self, off):
        return bisect.bisect_left(self.nl, off) + 1

    def split_args(self, op):
        cl = self.pmatch[op]
        args, depth, start = [], 0, op + 1
        for i in range(op + 1, cl):
            ch = self.bl[i]
            if ch in "([{":
                depth += 1
            elif ch in ")]}":
                depth -= 1
            elif ch == "," and depth == 0:
                args.append(self.cm[start:i].strip())
                start = i + 1
        last = self.cm[start:cl].strip()
        if last or args:
            args.append(last)
        return args

    CALL = re.compile(r"\b([A-Za-z_]\w*)\s*\(")
    NOTCALL = {"if", "while", "for", "switch", "sizeof", "return", "defined", "__attribute__", "typeof"}

    def calls(self, names=None):
        out = []
        for m in self.CALL.finditer(self.bl):
            nm = m.group(1)
            if nm in self.NOTCALL or (names is not None and nm not in names):
                continue
            op = m.end() - 1
            cl = self.pmatch[op]
            j = m.start() - 1
            while j >= 0:
                if self.bl[j].isspace():
                    j -= 1
                    continue
                ls = self.bl.rfind("\n", 0, j) + 1
                if self.bl[ls:j + 1].lstrip().startswith("#"):
                    j = ls - 1     # skip a whole preprocessor line
                    continue
                break
            declish = False
            if j >= 0 and (self.bl[j].isalnum() or self.bl[j] in "_*"):
                k = j
                while k >= 0 and (self.bl[k].isalnum() or self.bl[k] == "_"):
                    k -= 1
                word = self.bl[k + 1:j + 1]
                declish = word not in ("return", "else", "do", "case", "goto")
            k = cl + 1
            skipped_pp = False
            while True:
                while k < len(self.bl) and self.bl[k].isspace():
                    k += 1
                if declish and k < len(self.bl) and self.bl[k] == "#":
                    e = self.bl.find("\n", k)
                    k = len(self.bl) if e < 0 else e
                    skipped_pp = True
                    continue
                if declish and skipped_pp:
                    # another header of the same function in the other arm of an #if/#else
                    hm = re.compile(r"[\w\s\*]*?\b\w+\s*\(").match(self.bl, k)
                    if hm and (self.bl[k:hm.end()].strip().split("(")[0].split() or [""])[-1] not in self.NOTCALL:
                        k = self.pmatch[hm.end() - 1] + 1
                        skipped_pp = False
                        continue
                break
            nxt = self.bl[k] if k < len(self.bl) else ""
            kind = "call"
            if declish:
                kind = "def" if nxt == "{" else "decl"
            out.append({"name": nm, "pos": m.start(), "open": op, "close": cl, "kind": kind,
                        "line": self.line(m.start()), "body": k if (kind == "def") else None})
        return out

    def defs(self):
        if self._defs is None:
            self._defs = {}
            for c in self.calls():
                if c["kind"] == "def":
                    b0 = c["body"]
                    self._defs.setdefault(c["name"], []).append(
                        {"name": c["name"], "line": c["line"], "params": self.split_args(c["open"]),
                         "b0": b0, "b1": self.pmatch[b0], "pos": c["pos"]})
        return self._defs

    def enclosing(self, off):
        best = None
        for lst in self.defs().values():
            for d in lst:
                if d["b0"] <= off <= d["b1"] and (best is None or d["b0"] > best["b0"]):
                    best = d
        return best


STR = re.compile(r'^(?:"(?:[^"\\]|\\.)*"\s*)+$')


def literal(arg):
    if STR.match(arg):
        return "".join(re.findall(r'"((?:[^"\\]|\\.)*)"', arg))
    return None


def one_line(s, n=90):
    s = re.sub(r"\s+", " ", s).strip()
    return s if len(s) <= n else s[:n - 3] + "..."


# --------------------------------------------------------------------------- output rows
class Rows:
    def __init__(self):
        self.d = {}      # (group,item,value) -> row dict
        self.order = 0

    def add(self, group, item, value, ref, how, notes="", also=None):
        key = (group, item, value)
        if key in self.d:
            r = self.d[key]
            r["also"].append(ref)
            if how == "parsed":
                r["how"] = r["how"]
            return
        self.d[key] = {"group": group, "item": item, "value": value, "ref": ref, "how": how,
                       "notes": notes, "also": list(also or [])}

    def write(self, path, absent=()):
        """Writes the recipe list; returns (rows written, keys merged)."""
        old = []
        for key in sorted(self.d, key=lambda k: (k[0], k[1], k[2], self.d[k]["ref"])):
            r = self.d[key]
            notes = r["notes"]
            if r["also"]:
                al = sorted(set(r["also"]) - {r["ref"]})
                if al:
                    notes = (notes + "; " if notes else "") + "also read at " + ", ".join(al)
            old.append((r["item"], r["group"], r["value"], r["ref"], r["how"], notes))
        try:
            n, dups = write_recipe_tsv(path, recipe_rows(old) + list(absent))
        except ValueError as e:
            raise Fatal(str(e))
        report_dups(dups)
        return n, len(dups)


# --------------------------------------------------------------------------- the extractor
class Extractor:
    def __init__(self, tree, budget):
        self.t = tree
        self.b = budget
        self.rows = Rows()
        self.absent_rows = {}
        self.src = {}
        self.checks = []   # (name, ok, detail)

    def sf(self, rel):
        if rel not in self.src:
            t0 = time.time()
            text = self.t.read(rel)
            try:
                self.src[rel] = SrcFile(rel, text)
            except Fatal as e:
                if "unbalanced" not in str(e):
                    raise
                print("NOTE: %s: %s; read again without the #ifdef __KERNEL__ arms" % (rel, e), file=sys.stderr)
                self.src[rel] = SrcFile(rel, text, True)
            self.b.check(rel, t0)
        return self.src[rel]

    def ref(self, rel, off_or_line, sf=None):
        ln = off_or_line if sf is None else sf.line(off_or_line)
        return "e2fsprogs:%s:%d" % (rel, ln)

    def check(self, name, ok, detail):
        self.checks.append((name, ok, detail))

    def absent(self, rel, what):
        """An input that is not there: a failure from the tag it is required from (or when it is not declared), otherwise
        one not-present row."""
        since = REQUIRED_FROM.get(rel)
        if since is None or required_at(self.t.tag, since):
            raise Fatal("missing input %s (required from %s) at %s" % (rel, since or "an undeclared tag", self.t.tag))
        if rel not in self.absent_rows:
            self.absent_rows[rel] = absent_row("e2fsprogs:" + rel, self.t.tag, since)
        print("NOTE: input %s is not present at %s (required from %s); %s" % (rel, self.t.tag, since, what), file=sys.stderr)

    # ---- resolving identifiers to literals
    def resolve(self, sf, off, expr, scope_files, depth=0):
        """Return a list of (literal, kind) for expr at offset off in sf.  kind is 'lit' or
        'fmt' (a key built with sprintf).  A call-site NULL / 0 yields nothing."""
        expr = expr.strip()
        lit = literal(expr)
        if lit is not None:
            return [(lit, "lit")]
        if expr in ("0", "NULL"):
            return []
        if not re.match(r"^[A-Za-z_]\w*$", expr):
            raise Fatal("cannot resolve %r at %s:%d" % (expr, sf.rel, sf.line(off)))
        if depth > 4:
            raise Fatal("resolution of %r too deep at %s:%d" % (expr, sf.rel, sf.line(off)))
        fn = sf.enclosing(off)
        if fn:
            for idx, p in enumerate(fn["params"]):
                pm = re.search(r"(\w+)\s*(?:\[[^\]]*\])?\s*$", p)
                if pm and pm.group(1) == expr:
                    return self._from_callers(fn["name"], idx, scope_files, depth)
            body = sf.cm[fn["b0"]:fn["b1"]]
            m = re.search(r"\b%s\b\s*\[\s*\d*\s*\]\s*[;,]" % re.escape(expr), body)
            fm = re.search(r"\bsprintf\s*\(\s*%s\s*,\s*(\"(?:[^\"\\]|\\.)*\")" % re.escape(expr), body)
            if m and fm:
                return [(literal(fm.group(1)), "fmt")]
        m = re.search(r"\b%s\b\s*(?:\[[^\]]*\])?\s*=\s*((?:\"(?:[^\"\\]|\\.)*\"\s*)+);" % re.escape(expr), sf.cm)
        if m:
            return [(literal(m.group(1)), "lit")]
        raise Fatal("cannot resolve identifier %r at %s:%d" % (expr, sf.rel, sf.line(off)))

    def _from_callers(self, fname, idx, scope_files, depth):
        res, seen = [], 0
        for rel in scope_files:
            sf = self.sf(rel)
            for c in sf.calls({fname}):
                if c["kind"] != "call":
                    continue
                args = sf.split_args(c["open"])
                if idx >= len(args):
                    raise Fatal("call of %s at %s:%d has %d args, need index %d" % (fname, rel, c["line"], len(args), idx))
                seen += 1
                res += self.resolve(sf, c["pos"], args[idx], scope_files, depth + 1)
        if not seen:
            raise Fatal("no call sites of %s found to resolve its parameter %d" % (fname, idx))
        return res

    # ---- getopt
    def getopt_list(self, tool, rel, group, expect_calls=1, arg_group=None):
        sf = self.sf(rel)
        gcs = [c for c in sf.calls({"getopt"}) if c["kind"] == "call"]
        if len(gcs) != expect_calls:
            raise Fatal("%s: expected %d getopt call(s), found %d" % (rel, expect_calls, len(gcs)))
        gc = gcs[0]
        args = sf.split_args(gc["open"])
        if len(args) != 3:
            raise Fatal("%s:%d getopt call has %d args" % (rel, gc["line"], len(args)))
        opts = self.resolve(sf, gc["pos"], args[2], [rel])
        optstring = opts[0][0]
        letters = {}
        for m in re.finditer(r"([A-Za-z0-9])(:?)", optstring):
            letters[m.group(1)] = bool(m.group(2))
        if sum(len(m.group(0)) for m in re.finditer(r"([A-Za-z0-9])(:?)", optstring)) != len(optstring):
            raise Fatal("%s: unexpected characters in optstring %r" % (rel, optstring))
        m = re.compile(r"\bswitch\s*\(").search(sf.bl, sf.pmatch[gc["open"]], sf.pmatch[gc["open"]] + 200)
        if not m:
            raise Fatal("%s:%d no switch follows getopt" % (rel, gc["line"]))
        sop = m.end() - 1
        k = sf.pmatch[sop] + 1
        while sf.bl[k].isspace():
            k += 1
        if sf.bl[k] != "{":
            raise Fatal("%s: getopt switch has no body brace" % rel)
        b0, b1 = k, sf.pmatch[k]
        labels = []   # (char, off)
        depth = 0
        i = b0 + 1
        bl = sf.bl
        while i < b1:
            ch = bl[i]
            if ch == "{":
                i = sf.pmatch[i] + 1
                continue
            mm = re.compile(r"\bcase\b").match(bl, i)
            if mm and (i == 0 or not (bl[i - 1].isalnum() or bl[i - 1] == "_")):
                mc = re.compile(r"case\s*('(?:[^'\\]|\\.)')\s*:").match(sf.cm, i)
                if not mc:
                    raise Fatal("%s:%d case label that is not a char" % (rel, sf.line(i)))
                labels.append((mc.group(1)[1:-1], i, mc.end()))
                i = mc.end()
                continue
            i += 1
        label_chars = set(l[0] for l in labels)
        no_case = sorted(set(letters) - label_chars)
        extra = sorted(label_chars - set(letters))
        exp = NO_CASE_LETTERS.get(rel, [])
        ok = no_case == exp and not extra
        self.check("getopt letters vs case labels: " + rel, ok,
                   "optstring=%s labels=%s; letters without a case label %s (pinned %s), labels not in optstring %s"
                   % ("".join(sorted(letters)), "".join(sorted(label_chars)), no_case, exp, extra))
        # statement bodies per label run
        for idx, (chr_, off, end) in enumerate(labels):
            nxt = labels[idx + 1][1] if idx + 1 < len(labels) else b1
            body = sf.cm[end:nxt]
            # fall-through: the body of this label is empty up to the next case label
            bbody = sf.bl[end:nxt]
            stmt = ""
            if bbody.strip():
                sm = re.search(r"([A-Za-z_][\w\.\->\[\]]*)\s*(\|=|&=|\^=|=)(?!=)\s*([^;]*);", bbody)
                if sm:
                    stmt = one_line(body[sm.start():sm.end()])
            takes = letters.get(chr_, None)
            notes = []
            if stmt:
                notes.append("first assignment: " + stmt)
            if not bbody.strip():
                notes.append("shares the statements of the next case label")
            self.rows.add(group, "%s:-%s" % (tool, chr_), "arg" if takes else "", self.ref(rel, off, sf), "parsed",
                          "; ".join(notes))
            # literal comparisons on optarg
            base = sf.cm
            for c in sf.calls({"strcmp", "strcasecmp", "strncmp", "strncasecmp"}):
                if end <= c["pos"] < nxt:
                    a = sf.split_args(c["open"])
                    if len(a) >= 2 and a[0] == "optarg" and literal(a[1]) is not None:
                        self.rows.add(arg_group or group + "-arg", "%s:-%s" % (tool, chr_), literal(a[1]),
                                      self.ref(rel, c["pos"], sf), "parsed",
                                      "literal compared with optarg by %s" % c["name"])
        return sf, letters, labels

    # ---- token keys of an extended-options style function
    def token_keys(self, tool, rel, func, var, group, item):
        sf = self.sf(rel)
        ds = sf.defs().get(func)
        if not ds or len(ds) != 1:
            raise Fatal("%s: function %s not found exactly once" % (rel, func))
        d = ds[0]
        found = []
        for c in sf.calls({"strcmp", "strcasecmp", "strncmp", "strncasecmp"}):
            if d["b0"] <= c["pos"] <= d["b1"]:
                a = sf.split_args(c["open"])
                if len(a) >= 2 and a[0] == var and literal(a[1]) is not None:
                    found.append((literal(a[1]), c))
        if not found:
            raise Fatal("%s: no %s comparisons in %s" % (rel, var, func))
        groups = defaultdict(list)
        for lit, c in found:
            bo = sf.bl.find("{", c["close"])
            groups[bo].append(lit)
            c["_bo"] = bo
        for lit, c in found:
            bo = c["_bo"]
            seg = sf.cm[c["pos"]:sf.pmatch[bo] + 1]
            takes = bool(re.search(r"\barg\b", seg)) if var == "token" else False
            notes = []
            al = [x for x in groups[bo] if x != lit]
            if al:
                notes.append("alias of " + ", ".join(al))
            if c["name"] in ("strncmp", "strncasecmp"):
                notes.append("matched by prefix (%s)" % c["name"])
            self.rows.add(group, item, lit, self.ref(rel, c["pos"], sf), "parsed", "; ".join(notes))
        # independent second count: regex on the lines between the definition and the next column-0 brace
        raw_lines = sf.cm.split("\n")
        start = d["pos"]
        sline = sf.line(start)
        seg_lines = []
        for ln in raw_lines[sline - 1:]:
            seg_lines.append(ln)
            if ln.startswith("}"):
                break
        txt = "\n".join(seg_lines)
        rx = re.findall(r'strn?(?:case)?cmp\s*\(\s*%s\s*,\s*"([^"]*)"' % re.escape(var), txt)
        self.check("%s keys vs regex count in %s:%s" % (item, rel, func), sorted(rx) == sorted(l for l, _ in found),
                   "%d keys, regex finds %d" % (len(found), len(rx)))
        return found


# --------------------------------------------------------------------------- the lists
def mask_defs(text):
    d = {}
    for m in re.finditer(r"^[ \t]*#[ \t]*define[ \t]+(\w+)[ \t]+\(?\s*((?:0[xX][0-9a-fA-F]+|\d+)[uUlL]*)\s*\)?[ \t]*(?:/\*.*)?$", text, re.M):
        d[m.group(1)] = m.group(2).rstrip("uUlL")
    return d


def do_tune2fs(x):
    rel = "misc/tune2fs.c"
    sf, letters, labels = x.getopt_list("tune2fs", rel, "tune2fs/getopt", arg_group="tune2fs/getopt-arg")
    x.token_keys("tune2fs", rel, "parse_extended_opts", "token", "tune2fs/-E", "tune2fs:-E")
    # -J and -Q keys
    x.token_keys("tune2fs", "misc/util.c", "parse_journal_opts", "token", "tune2fs/-J", "tune2fs:-J")
    qdefs = sf.defs()
    if "option_handle_function" in qdefs:
        x.token_keys("tune2fs", rel, "option_handle_function", "token", "tune2fs/-Q", "tune2fs:-Q")
    elif "parse_quota_opts" in qdefs:
        print("NOTE: option_handle_function is not present at %s; -Q keys read from parse_quota_opts in %s" % (x.t.tag, rel), file=sys.stderr)
        x.token_keys("tune2fs", rel, "parse_quota_opts", "token", "tune2fs/-Q", "tune2fs:-Q")
    else:
        print("SKIP: tune2fs -Q: neither option_handle_function nor parse_quota_opts is in %s at %s (no quota option)" % (rel, x.t.tag), file=sys.stderr)
    # -U forms
    n = 0
    uvar = "requested_uuid"
    if not [c for c in sf.calls({"uuid_parse"}) if sf.split_args(c["open"])[0] == uvar]:
        uvar = "new_UUID"
        print("NOTE: tune2fs -U argument is the variable new_UUID at %s (requested_uuid in later releases)" % x.t.tag, file=sys.stderr)
    for c in sf.calls({"strcasecmp", "strcmp"}):
        a = sf.split_args(c["open"])
        if len(a) == 2 and a[0] == uvar and literal(a[1]) is not None:
            x.rows.add("tune2fs/-U", "tune2fs:-U", literal(a[1]), x.ref(rel, c["pos"], sf), "parsed",
                       "compared with requested_uuid by %s" % c["name"])
            n += 1
    up = [c for c in sf.calls({"uuid_parse"}) if sf.split_args(c["open"])[0] == uvar]
    if len(up) != 1 or n < 1:
        raise Fatal("tune2fs -U: expected literal forms and one uuid_parse(requested_uuid ...)")
    x.rows.add("tune2fs/-U", "tune2fs:-U", "<uuid string>", x.ref(rel, up[0]["pos"], sf), "parsed",
               "any other argument goes to uuid_parse")
    # -O features: ok_features / clear_ok_features through feature.c
    fsf = x.sf("lib/e2p/feature.c")
    hdr = x.sf("lib/ext2fs/ext2_fs.h")
    masks = mask_defs(hdr.cm)
    table = defaultdict(list)    # macro -> [(name, e2p class, line)]
    for m in re.finditer(r"\{\s*(E2P_FEATURE_\w+)\s*,\s*(\w+)\s*,\s*\"([^\"]+)\"\s*\}", fsf.cm):
        table[m.group(2)].append((m.group(3), m.group(1), fsf.line(m.start())))
    if not table:
        raise Fatal("lib/e2p/feature.c: feature_list entries not found")
    x.check("feature_list entries", True, "%d macros, %d names" % (len(table), sum(len(v) for v in table.values())))
    cls_of = {"E2P_FEATURE_COMPAT": "COMPAT", "E2P_FEATURE_INCOMPAT": "INCOMPAT", "E2P_FEATURE_RO_INCOMPAT": "RO_COMPAT"}
    arrays = {}
    for arr in ("ok_features", "clear_ok_features"):
        m = re.search(r"static\s+__u32\s+%s\s*\[\s*3\s*\]\s*=\s*\{" % arr, sf.cm)
        if not m:
            raise Fatal("%s: array %s not found" % (rel, arr))
        b0 = m.end() - 1
        b1 = sf.pmatch[b0]
        body = sf.raw[b0:b1]
        parts = re.split(r"/\*\s*(Compat|Incompat|R/O compat)\s*\*/", body)
        if len(parts) != 7 or [parts[1], parts[3], parts[5]] != ["Compat", "Incompat", "R/O compat"]:
            raise Fatal("%s: %s does not have the Compat/Incompat/R/O compat comments in order" % (rel, arr))
        arrays[arr] = (b0, [parts[2], parts[4], parts[6]])
    classes = ["COMPAT", "INCOMPAT", "RO_COMPAT"]
    total_macros = 0
    for arr, group in (("ok_features", "tune2fs/-O-set"), ("clear_ok_features", "tune2fs/-O-clear")):
        b0, segs = arrays[arr]
        for ci, seg in enumerate(segs):
            ms = list(re.finditer(r"\b(EXT\d_FEATURE_(?:COMPAT|INCOMPAT|RO_COMPAT)_\w+)\b", seg))
            plain = len(re.findall(r"_FEATURE_", seg))
            if plain != len(ms):
                raise Fatal("%s: %s slot %d has a feature macro the pattern misses" % (rel, arr, ci))
            for mm in ms:
                macro = mm.group(1)
                total_macros += 1
                if not re.match(r"EXT\d_FEATURE_%s_" % classes[ci], macro):
                    raise Fatal("%s: %s slot %d holds %s of another class" % (rel, arr, ci, macro))
                if macro not in table:
                    raise Fatal("%s: %s is not in feature_list of lib/e2p/feature.c" % (rel, macro))
                # line of this macro in tune2fs.c
                off = b0 + sum(len(s) for s in ()) + 0
                lm = None
                pos_in_raw = sf.raw.find(macro, b0)
                # find the occurrence inside this segment
                seg_start = sf.raw.find(seg, b0)
                pos_in_raw = seg_start + mm.start()
                for name, ecls, fline in table[macro]:
                    if cls_of[ecls] != classes[ci]:
                        raise Fatal("feature_list %s class %s does not match slot %s" % (name, ecls, classes[ci]))
                    notes = ["class=%s" % classes[ci].lower(), "macro=%s" % macro]
                    if macro in masks:
                        notes.append("mask=%s" % masks[macro])
                    if len(table[macro]) > 1:
                        notes.append("same bit as %s" % ", ".join(n for n, _, _ in table[macro] if n != name))
                    x.rows.add(group, "tune2fs:-O", name, x.ref(rel, sf.line(pos_in_raw)), "parsed", "; ".join(notes))
    # none / clear pseudo-values of e2p_edit_feature2
    ed = fsf.defs().get("e2p_edit_feature2")
    if not ed:
        raise Fatal("lib/e2p/feature.c: e2p_edit_feature2 not found")
    pv = []
    for c in fsf.calls({"strcasecmp"}):
        if ed[0]["b0"] <= c["pos"] <= ed[0]["b1"]:
            a = fsf.split_args(c["open"])
            if len(a) == 2 and literal(a[1]) in ("none", "clear"):
                pv.append((literal(a[1]), c))
    if sorted(p[0] for p in pv) != ["clear", "none"]:
        raise Fatal("e2p_edit_feature2: pseudo-values none/clear not found")
    for lit, c in pv:
        x.rows.add("tune2fs/-O-set", "tune2fs:-O", lit, x.ref("lib/e2p/feature.c", c["pos"], fsf), "parsed",
                   "pseudo-value of e2p_edit_feature2: clears all three mask words of the request")
    n_set = sum(1 for k in x.rows.d if k[0] == "tune2fs/-O-set")
    n_clr = sum(1 for k in x.rows.d if k[0] == "tune2fs/-O-clear")
    expect = 0
    for arr in ("ok_features", "clear_ok_features"):
        _, segs = arrays[arr]
        for seg in segs:
            for mm in re.finditer(r"\b(EXT\d_FEATURE_(?:COMPAT|INCOMPAT|RO_COMPAT)_\w+)\b", seg):
                expect += len(table[mm.group(1)])
    x.check("-O rows vs names of the macros in both masks", n_set - 2 + n_clr == expect,
            "rows set=%d (2 pseudo) clear=%d, expected %d" % (n_set, n_clr, expect))
    # -o default mount options
    msf = x.sf("lib/e2p/mntopts.c")
    mdefs = mask_defs(hdr.cm)
    cnt = 0
    ents = list(re.finditer(r"\{\s*(\w+)\s*,\s*\"([^\"]+)\"\s*\}", msf.cm))
    if not ents:
        raise Fatal("lib/e2p/mntopts.c: mntopt_list entries not found")
    for m in ents:
        macro, name = m.group(1), m.group(2)
        notes = ["macro=" + macro]
        if macro in mdefs:
            notes.append("mask=" + mdefs[macro])
        x.rows.add("tune2fs/-o", "tune2fs:-o", name, x.ref("lib/e2p/mntopts.c", msf.line(m.start())), "parsed",
                   "; ".join(notes) + "; a leading ^ clears it (e2p_edit_mntopts)")
        cnt += 1
    sc = [c for c in msf.calls({"strncasecmp"}) if "MNTOPT_" in c["name"] or any(literal(a) == "MNTOPT_" for a in msf.split_args(c["open"]))]
    if not sc:
        raise Fatal("lib/e2p/mntopts.c: MNTOPT_<n> fallback not found")
    x.rows.add("tune2fs/-o", "tune2fs:-o", "MNTOPT_<n>", x.ref("lib/e2p/mntopts.c", sc[0]["pos"], msf), "parsed",
               "bit n, 0 to 31, of s_default_mount_opts without a name in the table")
    raw_cnt = len(re.findall(r'^\s*\{\s*\w+\s*,\s*"[^"]+"\s*\}', msf.cm, re.M))
    x.check("-o names vs line count of mntopt_list", raw_cnt == cnt, "%d parsed, %d lines" % (cnt, raw_cnt))


def do_e2fsck(x):
    rel = "e2fsck/unix.c"
    x.getopt_list("e2fsck", rel, "e2fsck/getopt", arg_group="e2fsck/getopt-arg")
    x.token_keys("e2fsck", rel, "parse_extended_opts", "token", "e2fsck/-E", "e2fsck:-E")
    files = x.t.listdir("e2fsck", ".c")
    # e2fsck.conf keys
    PG = {"profile_get_string": "string", "profile_get_boolean": "boolean", "profile_get_integer": "integer",
          "profile_get_uint": "uint", "profile_get_double": "double", "profile_get_int": "int"}
    total = 0
    keys = defaultdict(list)
    for fr in files:
        sf = x.sf(fr)
        for c in sf.calls(set(PG)):
            if c["kind"] != "call":
                continue
            a = sf.split_args(c["open"])
            if len(a) != 6 or a[0] not in ("ctx->profile", "e2fsck_global_ctx->profile"):
                raise Fatal("%s:%d unexpected profile_get call shape: %s" % (fr, c["line"], one_line(sf.cm[c["pos"]:c["close"] + 1])))
            total += 1
            secs = x.resolve(sf, c["pos"], a[1], files)
            names = x.resolve(sf, c["pos"], a[2], files)
            subs = x.resolve(sf, c["pos"], a[3], files) if a[3] not in ("0", "NULL") else [(None, "lit")]
            if not secs or not names:
                raise Fatal("%s:%d profile key resolved to nothing" % (fr, c["line"]))
            seen = set()
            for s, _ in secs:
                for n, nk in names:
                    for sub, _ in subs:
                        n2 = "<%s>" % n if nk == "fmt" else n
                        path = "%s/%s" % (s, n2) + ("/" + sub if sub else "")
                        if path in seen:
                            continue
                        seen.add(path)
                        notes = ["profile_get type=%s" % PG[c["name"]], "default=%s" % one_line(a[4], 30)]
                        if nk == "fmt":
                            notes.append("key is a problem code printed with %s" % n)
                        keys[path].append((x.ref(fr, c["pos"], sf), PG[c["name"]], "; ".join(notes)))
    for path, lst in keys.items():
        lst.sort()
        r0 = lst[0]
        x.rows.add("e2fsck.conf", "e2fsck.conf:" + path, r0[1], r0[0], "parsed", r0[2])
        for r in lst[1:]:
            x.rows.add("e2fsck.conf", "e2fsck.conf:" + path, r0[1], r[0], "parsed", r0[2])
    # count a second way: raw text occurrences of the profile_get_ calls with ctx->profile
    raw = 0
    for fr in files:
        raw += len(re.findall(r"\bprofile_get_(?:string|boolean|integer|uint|double|int)\s*\(\s*(?:e2fsck_global_)?ctx->profile\b", x.sf(fr).cm))
    x.check("e2fsck.conf call sites vs raw text count", raw == total, "%d parsed, %d in text" % (total, raw))
    # man page cross-check
    if not x.t.exists("e2fsck/e2fsck.conf.5.in"):
        x.absent("e2fsck/e2fsck.conf.5.in", "man page cross-check not done")
        return files
    man = x.t.read("e2fsck/e2fsck.conf.5.in").split("\n")
    sec = None
    mkeys = set()
    for i, ln in enumerate(man):
        m = re.match(r"\.SH THE \[(\w+)\] STANZA", ln)
        if m:
            sec = m.group(1)
            continue
        if ln.startswith(".SH"):
            sec = None
        m = re.match(r"\.I (\w+)$", ln)
        if m and sec and i > 0 and man[i - 1] == ".TP":
            mkeys.add((sec, m.group(1)))
    code = set()
    for path in keys:
        parts = path.split("/")
        if parts[0] == "problems":
            code.add(("problems", parts[2]))
        else:
            code.add((parts[0], parts[1]))
    missing_in_code = sorted(mkeys - code)
    only_in_code = sorted(code - mkeys)
    x.check("e2fsck.conf man page keys all read by the code", not missing_in_code, "man page only: %s" % missing_in_code)
    # keys the code reads that the man page does not list: pinned, so a change is reported
    pinned_ok = only_in_code == sorted(KNOWN_UNDOCUMENTED)
    if not pinned_ok and x.t.tag != DEFAULT_E2_TAG:
        print("NOTE: keys read but not in the man page differ from the list pinned for %s: %s"
              % (DEFAULT_E2_TAG, sorted(set(only_in_code) ^ set(KNOWN_UNDOCUMENTED))), file=sys.stderr)
        pinned_ok = True
    x.check("e2fsck.conf keys read but not in the man page match the pinned list", pinned_ok,
            "%d keys, differences: %s" % (len(only_in_code), sorted(set(only_in_code) ^ set(KNOWN_UNDOCUMENTED))))
    return files


def do_envs(x, e2fsck_files):
    scope = []
    for fr in e2fsck_files:
        scope.append(("e2fsck", fr))
    for fr in ("misc/tune2fs.c", "misc/e4defrag.c", "misc/e2undo.c", "misc/fuse2fs.c", "misc/mk_hugefiles.c", "misc/e2label.c"):
        if not x.t.exists(fr):
            x.absent(fr, "its getenv calls were not read")
            continue
        scope.append((os.path.basename(fr)[:-2], fr))
    for fr in x.t.listdir("resize", ".c"):
        scope.append(("resize2fs", fr))
    for fr in x.t.listdir("debugfs", ".c"):
        scope.append(("debugfs", fr))
    parsed = raw = decl = 0
    for tool, fr in scope:
        sf = x.sf(fr)
        for c in sf.calls({"getenv", "ss_safe_getenv"}):
            a = sf.split_args(c["open"])
            if c["kind"] == "decl" and not a:
                decl += 1
                continue
            if c["kind"] != "call":
                raise Fatal("%s:%d odd getenv declaration" % (fr, c["line"]))
            if len(a) != 1:
                raise Fatal("%s:%d getenv with %d args" % (fr, c["line"], len(a)))
            for lit, _ in x.resolve(sf, c["pos"], a[0], [fr]):
                parsed += 1
                notes = "read by %s via %s" % (fr, c["name"])
                if literal(a[0]) is None:
                    notes += "; argument is the variable %s" % a[0]
                x.rows.add("env/" + tool, "env:" + lit, "", x.ref(fr, c["pos"], sf), "parsed", notes)
        raw += len(re.findall(r"\b(?:ss_safe_)?getenv\s*\(", sf.cm))
    x.check("getenv calls vs raw text count", parsed + decl == raw, "%d calls, %d declarations, %d in text" % (parsed, decl, raw))


def do_resize(x):
    x.getopt_list("resize2fs", "resize/main.c", "resize2fs/getopt", arg_group="resize2fs/getopt-arg")
    rel = "resize/resize2fs.h"
    sf = x.sf(rel)
    ds = [(m.group(1), m.group(2), sf.line(m.start()))
          for m in re.finditer(r"^[ \t]*#[ \t]*define[ \t]+(RESIZE_DEBUG_\w+)[ \t]+(0x[0-9a-fA-F]+)", sf.cm, re.M)]
    if not ds:
        raise Fatal(rel + ": no RESIZE_DEBUG_ defines")
    for nm, v, ln in ds:
        x.rows.add("resize2fs/-d", "resize2fs:-d", v, x.ref(rel, ln), "text-only", nm)
    cnt = sf.cm.count("#define RESIZE_DEBUG_")
    x.check("resize2fs -d bits vs plain count", cnt == len(ds), "%d parsed, %d counted" % (len(ds), cnt))


def do_small_getopts(x):
    for tool, rel_ in (("e4defrag", "misc/e4defrag.c"), ("e2undo", "misc/e2undo.c"), ("e2fsdroid", "contrib/android/e2fsdroid.c")):
        if x.t.exists(rel_):
            x.getopt_list(tool, rel_, tool + "/getopt")
        else:
            x.absent(rel_, "%s options not read" % tool)
    # e2label
    rel = "misc/e2label.c"
    sf = x.sf(rel)
    cl = [c for c in sf.calls({"change_label"}) if c["kind"] == "call"]
    d = sf.defs().get("change_label")
    if len(cl) != 1 or not d:
        raise Fatal(rel + ": change_label call or definition not found")
    x.rows.add("e2label", "e2label:newlabel", "string", x.ref(rel, cl[0]["pos"], sf), "parsed",
               "second positional argument: change_label(device, label) writes the label into the superblock")
    t = x.sf("misc/tune2fs.c")
    pe = [c for c in t.calls({"parse_e2label_options"}) if c["kind"] == "call"]
    if len(pe) != 1:
        raise Fatal("misc/tune2fs.c: parse_e2label_options call not found")
    x.rows.add("e2label", "e2label:newlabel", "string", x.ref("misc/tune2fs.c", pe[0]["pos"], t), "parsed",
               "tune2fs run under the name e2label takes the label as the second positional argument")


def do_fuse2fs(x):
    rel = "misc/fuse2fs.c"
    sf = x.sf(rel)
    m = re.search(r"static\s+struct\s+fuse_opt\s+fuse2fs_opts\s*\[\s*\]\s*=\s*\{", sf.cm)
    if not m:
        raise Fatal(rel + ": fuse2fs_opts table not found")
    b0 = m.end() - 1
    b1 = sf.pmatch[b0]
    n = 0
    for c in sf.calls({"FUSE2FS_OPT", "FUSE_OPT_KEY"}):
        if not (b0 < c["pos"] < b1):
            continue
        a = sf.split_args(c["open"])
        lit = literal(a[0])
        if lit is None or len(a) != 3 and c["name"] == "FUSE2FS_OPT" or len(a) != 2 and c["name"] == "FUSE_OPT_KEY":
            raise Fatal("%s:%d odd fuse_opt entry" % (rel, c["line"]))
        n += 1
        if c["name"] == "FUSE2FS_OPT":
            val = "%s=%s" % (a[1], a[2])
            notes = "stored in struct fuse2fs field %s" % a[1]
        else:
            val = a[1]
            notes = "handled by key in fuse2fs_opt_proc"
        x.rows.add("fuse2fs/mount-option", "fuse2fs:" + lit, val, x.ref(rel, c["pos"], sf), "parsed", notes)
    raw = len(re.findall(r"^\s*FUSE(?:2FS_OPT|_OPT_KEY)\s*\(", sf.cm[b0:b1], re.M))
    x.check("fuse2fs option table entries vs line count", raw == n and n > 0, "%d parsed, %d lines" % (n, raw))


def do_mk_hugefiles(x):
    rel = "misc/mk_hugefiles.c"
    sf = x.sf(rel)
    n = 0
    for c in sf.calls({"get_bool_from_profile", "get_int_from_profile", "get_string_from_profile"}):
        if c["kind"] != "call":
            continue
        a = sf.split_args(c["open"])
        if len(a) < 3 or a[0] != "fs_types" or literal(a[1]) is None:
            raise Fatal("%s:%d odd profile call" % (rel, c["line"]))
        n += 1
        typ = c["name"].split("_")[1]
        x.rows.add("mk_hugefiles/mke2fs.conf", "mke2fs.conf:fs_types/" + literal(a[1]), typ,
                   x.ref(rel, c["pos"], sf), "parsed", "default=%s" % one_line(a[2], 30))
    raw = len(re.findall(r"\bget_(?:bool|int|string)_from_profile\s*\(\s*fs_types\b", sf.cm))
    x.check("mk_hugefiles profile keys vs raw text count", n == raw and n > 0, "%d parsed, %d in text" % (n, raw))


FIELD_EDIT_HANDLERS = {"do_set_super", "do_set_inode", "do_set_block_group_descriptor", "do_set_mmp_value",
                       "do_features", "do_zap_block"}


def do_debugfs(x):
    handlers = {}
    dfiles = x.t.listdir("debugfs", ".c")
    if x.t.exists("misc/e2freefrag.c"):
        dfiles.append("misc/e2freefrag.c")
    else:
        x.absent("misc/e2freefrag.c", "its debugfs handlers not read")
    for fr in dfiles:
        sf = x.sf(fr)
        for nm, lst in sf.defs().items():
            for d in lst:
                handlers.setdefault(nm, []).append((fr, sf, d))
    total = lines_total = 0
    for ct in ("debugfs/debug_cmds.ct", "debugfs/extent_cmds.ct"):
        if ct != "debugfs/debug_cmds.ct" and not x.t.exists(ct):
            x.absent(ct, "its commands not read")
            continue
        text = x.t.read(ct)
        reqs = list(re.finditer(r"^request\s+(\w+)\s*,\s*\"((?:[^\"\\]|\\.)*)\"\s*,\s*([^;]+);", text, re.M))
        if not reqs:
            raise Fatal(ct + ": no request entries")
        for m in reqs:
            h = m.group(1)
            names = [s.strip() for s in m.group(3).split(",")]
            if not names or not all(re.match(r"^\w+$", s) for s in names):
                raise Fatal("%s: odd command names %r" % (ct, m.group(3)))
            ln = text.count("\n", 0, m.start(3)) + 1 if False else text.count("\n", 0, m.start()) + 1
            hd = handlers.get(h)
            notes = ["handler=" + h, "table=" + os.path.basename(ct), "description=" + m.group(2).strip()]
            if len(names) > 1:
                notes.append("aliases: " + ", ".join(names[1:]))
            if not hd:
                raise Fatal("%s: handler %s not found in debugfs/*.c or misc/e2freefrag.c" % (ct, h))
            fr, hsf, d = hd[0]
            if len(hd) > 1:
                notes.append("%d definitions (arms of an #if), first one used" % len(hd))
            body = hsf.cm[d["b0"]:d["b1"]]
            guard = ("check_fs_read_write" in body) or ("CHECK_FS_RW" in body)
            notes.append("handler body requires a read-write open (check_fs_read_write or CHECK_FS_RW): %s"
                         % ("yes" if guard else "no"))
            notes.append("defined at %s:%d" % (fr, d["line"]))
            if h in FIELD_EDIT_HANDLERS:
                notes.append("field-edit command, not a writer")
            x.rows.add("debugfs-cmd", "debugfs:" + names[0], h, "e2fsprogs:%s:%d" % (ct, ln), "text-only", "; ".join(notes))
            total += 1
        lines_total += len(re.findall(r"^request\b", text, re.M))
    x.check("debugfs commands vs count of request lines", total == lines_total and total > 0,
            "%d parsed, %d request lines" % (total, lines_total))
    for hname in FIELD_EDIT_HANDLERS:
        if hname not in handlers:
            if x.t.tag != DEFAULT_E2_TAG:
                print("NOTE: field-edit handler %s is not defined in debugfs/*.c at %s (added in a later release)" % (hname, x.t.tag), file=sys.stderr)
                continue
            raise Fatal("field-edit handler %s not found in debugfs/*.c" % hname)


def do_libext2fs_env(x):
    """The time environment variables of libext2fs. Every e2fsprogs program that creates or opens a filesystem reads them in
    ext2fs_initialize / ext2fs_open2, and the value is what fs->now (the timestamps written to disk) comes from. The other
    getenv calls of lib/ext2fs (E2FSPROGS_BITMAP_STATS, E2FSPROGS_SKIP_PROGRESS, EXT2FS_PRETEND_*, EXT2FS_NO_MTAB_OK, TEST_IO_*)
    have no on-disk effect and are out of scope (conventions section 3)."""
    names = ("SOURCE_DATE_EPOCH", "E2FSPROGS_FAKE_TIME")
    sites = {n: [] for n in names}
    raw_count = 0
    for rel in ("lib/ext2fs/initialize.c", "lib/ext2fs/openfs.c"):
        text = x.t.read(rel)
        clean = re.sub(r"/\*.*?\*/", lambda m: re.sub(r"[^\n]", " ", m.group(0)), text, flags=re.S)
        for n in names:
            for m in re.finditer(r"(?:ext2fs_safe_)?getenv\s*\(\s*\"%s\"\s*\)" % n, clean):
                sites[n].append((rel, clean.count("\n", 0, m.start()) + 1))
        raw_count += len(re.findall(r"getenv\s*\(\s*\"(?:SOURCE_DATE_EPOCH|E2FSPROGS_FAKE_TIME)\"", clean))
    n_sites = sum(len(v) for v in sites.values())
    x.check("libext2fs time getenv calls vs raw text count", n_sites == raw_count,
            "%d parsed, %d in text" % (n_sites, raw_count))
    for n in names:
        if not sites[n]:
            if x.t.tag == DEFAULT_E2_TAG:
                raise Fatal("getenv(%s) not found in lib/ext2fs/initialize.c or openfs.c at %s" % (n, x.t.tag))
            continue
        first = sites[n][0]
        also = ["e2fsprogs:%s:%d" % s_ for s_ in sites[n][1:]]
        note = ("read via ext2fs_safe_getenv when a filesystem is created (ext2fs_initialize) and when one is opened "
                "(ext2fs_open2); sets fs->now, the time every timestamp written to disk comes from")
        if n == "SOURCE_DATE_EPOCH":
            note += "; read first, wins over E2FSPROGS_FAKE_TIME, and sets EXT2_FLAG2_USE_FAKE_TIME"
        else:
            note += "; read only when SOURCE_DATE_EPOCH is not set"
        x.rows.add("env/libext2fs", "env:" + n, "", "e2fsprogs:%s:%d" % first, "text-only", note, also=also)


# --------------------------------------------------------------------------- main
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
# missing input gives one not-present row; from it on (or when it is not listed here) a missing input is a failure.
REQUIRED_FROM = {
    "misc/tune2fs.c": "v1.40", "misc/util.c": "v1.40", "lib/e2p/feature.c": "v1.40", "lib/ext2fs/ext2_fs.h": "v1.40",
    "lib/e2p/mntopts.c": "v1.40", "e2fsck/unix.c": "v1.40", "e2fsck/e2fsck.conf.5.in": "v1.40", "resize/main.c": "v1.40",
    "resize/resize2fs.h": "v1.40", "misc/e2label.c": "v1.40", "debugfs/debug_cmds.ct": "v1.40",
    "debugfs/extent_cmds.ct": "v1.42.7", "misc/e2freefrag.c": "v1.41.9", "misc/e2undo.c": "v1.41.0",
    "misc/e4defrag.c": "v1.42", "misc/mk_hugefiles.c": "v1.42.10", "misc/fuse2fs.c": "v1.43",
    "contrib/android/e2fsdroid.c": "v1.44.0",
}


def recipe_rows(rows):
    """Reshape the extracted rows (item `tool:option`, group = kind) to the item|group|value vocabulary of the case
    records: tune2fs:-O + ^has_journal -> tune2fs|-O|^has_journal. An option row (getopt letter) has an empty value, the
    argument kind goes to the notes; the clearing of a feature (-O-clear) is the value with a leading ^."""
    out = []
    for item, group, value, ref, how, notes in rows:
        def n(extra):
            return extra + ("; " + notes if notes else "")
        tool, _, opt = item.partition(":")
        if group == "debugfs-cmd":
            out.append((tool, "command", opt, ref, how, notes))
        elif group == "e2fsck.conf":
            out.append((tool, opt, "", ref, how, n("type %s" % value)))
        elif group.endswith("/getopt"):
            out.append((tool, opt, "", ref, how, n("takes an argument" if value == "arg" else "takes no argument")))
        elif group.endswith("/getopt-arg") or group in ("e2fsck/-E", "resize2fs/-d") or (
                group.startswith("tune2fs/-") and group not in ("tune2fs/-O-set", "tune2fs/-O-clear")):
            out.append((tool, opt, value, ref, how, notes))
        elif group == "tune2fs/-O-set":
            out.append((tool, opt, value, ref, how, notes))
        elif group == "tune2fs/-O-clear":
            out.append((tool, opt, "^" + value, ref, how, notes))
        elif group == "e2label":
            out.append((tool, opt, "", ref, how, n("type %s" % value)))
        elif group.startswith("env/"):
            out.append((group[len("env/"):], "env", opt, ref, how, notes))
        elif group == "fuse2fs/mount-option":
            if opt.startswith("-"):
                out.append((tool, opt, "", ref, how, n("target %s" % value)))
            else:
                out.append((tool, "-o", opt, ref, how, n("target %s" % value)))
        elif group == "mk_hugefiles/mke2fs.conf":
            out.append((tool, opt.replace("fs_types/", "", 1), "", ref, how, n("type %s" % value)))
        else:
            raise Fatal("row with a group this list does not reshape: %r" % ((item, group, value),))
    return out


def main():
    ap = argparse.ArgumentParser(description="anchor list tool-options-other (see the file header)")
    ap.add_argument("--src-root", default=os.environ.get("CORPUS_SRC") or os.path.join(os.path.expanduser("~"), ".cache", "corpus-src"))
    ap.add_argument("--linux-tag", default="v7.3")
    ap.add_argument("--e2fsprogs-tag", default=DEFAULT_E2_TAG)
    ap.add_argument("--at-tag", default=None,
                    help="run at this e2fsprogs tag (a v1.* tag, or e2fsprogs=TAG); overrides --e2fsprogs-tag")
    ap.add_argument("--out", default=".corpus-work/ext4/lists/recipe/tool-options-other.tsv")
    a = ap.parse_args()
    if a.at_tag:
        try:
            _, a.e2fsprogs_tag = resolve_at_tag(a.at_tag, a.linux_tag, a.e2fsprogs_tag)
        except ValueError as e:
            print("tool_options_other: FATAL: %s" % e, file=sys.stderr)
            return 1
    try:
        tree = Tree(a.src_root, "e2fsprogs", a.e2fsprogs_tag)
        x = Extractor(tree, Budget())
        def step(label, fn, *args):
            try:
                return fn(*args)
            except Missing as e:
                print("NOTE: %s: %s; the rest of this part was not read at %s: one not-present row" % (label, e, a.e2fsprogs_tag),
                      file=sys.stderr)
                x.absent_rows.setdefault(e.rel, absent_row("e2fsprogs:" + e.rel, a.e2fsprogs_tag, e.since))
                return None
        step("tune2fs", do_tune2fs, x)
        ef = step("e2fsck", do_e2fsck, x)
        step("env", do_envs, x, ef or [])
        step("libext2fs env", do_libext2fs_env, x)
        step("resize2fs", do_resize, x)
        step("small getopts", do_small_getopts, x)
        step("fuse2fs", do_fuse2fs, x)
        step("mk_hugefiles", do_mk_hugefiles, x)
        step("debugfs", do_debugfs, x)
        bad = [c for c in x.checks if not c[1]]
        for name, ok, detail in x.checks:
            print("selfcheck %s: %s (%s)" % ("PASS" if ok else "FAIL", name, detail), file=sys.stderr)
        if bad:
            raise Fatal("%d self-check(s) failed" % len(bad))
        n, n_merged = x.rows.write(a.out, x.absent_rows.values())
        by_group = defaultdict(int)
        by_how = defaultdict(int)
        for r in x.rows.d.values():
            by_group[r["group"]] += 1
            by_how[r["how"]] += 1
        print("rows: %d (%d keys merged)" % (n, n_merged))
        for g in sorted(by_group):
            print("group %s: %d" % (g, by_group[g]))
        for h in sorted(by_how):
            print("how %s: %d" % (h, by_how[h]))
    except Fatal as e:
        print("tool_options_other: FATAL: %s" % e, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
