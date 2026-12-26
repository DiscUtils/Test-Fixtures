#!/usr/bin/env python3
"""check_sites.py - list every site in the ext4 driver and jbd2 that reports corruption or
validates on-disk data, every validation function, and the EXT4_ERR_* error codes.

Run (Git Bash, from the repository root):
    ~/.venvs/corpus/Scripts/python .claude/skills/corpus-ext4/scripts/invariants/check_sites.py \
        [--src-root DIR] [--linux-tag v7.3] [--e2fsprogs-tag v1.47.4] \
        --out .corpus-work/ext4/lists/invariant/check-sites.tsv

Needs: Python 3.8+ and `git` when the tag is not
a directory under <src-root>/<name>/<tag> (then files are read with `git show <tag>:<path>` from any
git checkout under <src-root>/<name>/).  No other packages: the enclosing function is resolved by a
text rule (kernel style: function body opens with `{` in column 0 and closes with `}` in column 0;
the name is the identifier before the first `(` of the signature lines above), so every row is
`text-only`.  --src-root defaults to $CORPUS_SRC, then ~/.cache/corpus-src.

Output TSV columns: item  group  value  key  ref  how  notes (key = item|group|value, unique; --at-tag linux=TAG|e2fsprogs=TAG pins tags)  (sorted by group, then item).
  item  = <file>:<function>#<n> (n-th site in that function, all groups counted), validators
          <file>:<function>, error codes the symbol as in the source.
  group = the call or code matched; `validator`; `err-code`.

Exit status is non-zero on: a missing expected file, an expected pattern with no match, a
function name that cannot be resolved, a per-file time over 60 s or total over 600 s, a
self-check mismatch.  Nothing is ever written as empty/ABSENT in place of an error.
"""
import argparse
import os
import re
import subprocess
import sys
import time

PER_FILE_LIMIT = 60.0
TOTAL_LIMIT = 600.0

SOURCES = {"linux": "v7.3", "e2fsprogs": "v1.47.4"}

# (group, regex over comment/string-blanked code).  Single token patterns; ext4_msg is handled apart.
SIMPLE_PATTERNS = [
    ("ext4_error(", r"\bext4_error\s*\("),
    ("ext4_error_inode(", r"\bext4_error_inode\s*\("),
    ("ext4_error_inode_block(", r"\bext4_error_inode_block\s*\("),
    ("ext4_error_file(", r"\bext4_error_file\s*\("),
    ("EXT4_ERROR_INODE(", r"\bEXT4_ERROR_INODE\s*\("),
    ("EXT4_ERROR_INODE_ERR(", r"\bEXT4_ERROR_INODE_ERR\s*\("),
    ("EXT4_ERROR_FILE(", r"\bEXT4_ERROR_FILE\s*\("),
    ("ext4_grp_locked_error(", r"\bext4_grp_locked_error\s*\("),
    ("__ext4_error*(", r"\b__ext4_error\w*\s*\("),
    ("ext4_std_error(", r"\bext4_std_error\s*\("),
    ("ext4_abort(", r"\bext4_abort\s*\("),
    ("ext4_warning(", r"\bext4_warning\s*\("),
    ("ext4_warning_inode(", r"\bext4_warning_inode\s*\("),
    ("jbd2_journal_abort(", r"\bjbd2_journal_abort\s*\("),
    ("-EFSCORRUPTED", r"-\s*EFSCORRUPTED\b"),
    ("-EFSBADCRC", r"-\s*EFSBADCRC\b"),
    ("EXT4_ERR_*", r"\bEXT4_ERR_(?!TRANSLATE\b)\w+"),
]
MSG_GROUPS = ("ext4_msg(KERN_ERR)", "ext4_msg(KERN_CRIT)")
JBD2_EIO_GROUP = "jbd2-EIO+log"
JBD2_EIO_RE = r"-\s*EIO\b"
JBD2_LOG_RE = r"\b(printk|pr_err|jbd_debug|jbd2_debug)\s*\("
JBD2_WINDOW = 8
# names of the reporting macros/functions themselves: their own definitions are not sites
REPORTER_NAMES = {
    "ext4_error", "ext4_error_inode", "ext4_error_inode_block", "ext4_error_file",
    "EXT4_ERROR_INODE", "EXT4_ERROR_INODE_ERR", "EXT4_ERROR_FILE", "ext4_grp_locked_error",
    "ext4_std_error", "ext4_abort", "ext4_warning", "ext4_warning_inode",
    "ext4_error_inode_err", "ext4_error_err",
}
PROTO_PREFIX_RE = r"^(extern\s+)?(static\s+)?(inline\s+)?(void|int|bool)\s+$"

VALIDATOR_NAME_RE = re.compile(r"check|verify|valid|sanity|csum_verify", re.I)

EXPECTED_FILES = {
    "linux": ["fs/ext4/ext4.h", "fs/ext4/super.c", "fs/ext4/inode.c", "fs/ext4/extents.c",
              "fs/ext4/dir.c", "fs/ext4/namei.c", "fs/ext4/ialloc.c", "fs/ext4/balloc.c",
              "fs/ext4/xattr.c", "fs/ext4/mmp.c", "fs/jbd2/journal.c", "fs/jbd2/recovery.c",
              "fs/jbd2/commit.c", "fs/jbd2/checkpoint.c"],
    "e2fsprogs": ["lib/e2p/errcode.c"],
}
# every group must have at least one row, else the extractor or the tag is wrong
REQUIRED_GROUPS = [g for g, _ in SIMPLE_PATTERNS] + list(MSG_GROUPS) + [JBD2_EIO_GROUP,
                                                                         "validator", "err-code"]


class Fail(Exception):
    pass


# ----------------------------------------------------------------------------- source access
class Source:
    def __init__(self, root, name, tag):
        self.name, self.tag = name, tag
        self.dir = os.path.join(root, name, tag)
        self.git_dir = None
        if os.path.isdir(self.dir):
            self.mode = "dir"
        else:
            base = os.path.join(root, name)
            cands = []
            if os.path.isdir(base):
                cands = sorted(os.path.join(base, d) for d in os.listdir(base)
                               if os.path.exists(os.path.join(base, d, ".git")))
            if not cands:
                raise Fail("source %s: no directory %s and no git checkout under %s"
                           % (name, self.dir, base))
            self.mode = "git"
            self.git_dir = cands[0]
            r = subprocess.run(["git", "-C", self.git_dir, "rev-parse", "--verify", "-q",
                                tag + "^{commit}"], capture_output=True, text=True)
            if r.returncode != 0:
                raise Fail("source %s: tag %s not in checkout %s" % (name, tag, self.git_dir))

    def read(self, path):
        if self.mode == "dir":
            p = os.path.join(self.dir, path)
            if not os.path.isfile(p):
                raise Fail("%s@%s: expected file missing: %s" % (self.name, self.tag, path))
            with open(p, "rb") as f:
                return f.read().decode("utf-8", "replace")
        r = subprocess.run(["git", "-C", self.git_dir, "show", "%s:%s" % (self.tag, path)],
                           capture_output=True)
        if r.returncode != 0:
            raise Fail("%s@%s: expected file missing (git show): %s" % (self.name, self.tag, path))
        return r.stdout.decode("utf-8", "replace")

    def listdir(self, prefix, suffixes):
        if self.mode == "dir":
            d = os.path.join(self.dir, prefix)
            if not os.path.isdir(d):
                raise Fail("%s@%s: expected directory missing: %s" % (self.name, self.tag, prefix))
            names = sorted(os.listdir(d))
        else:
            r = subprocess.run(["git", "-C", self.git_dir, "ls-tree", "--name-only", self.tag,
                                prefix.rstrip("/") + "/"], capture_output=True, text=True)
            if r.returncode != 0 or not r.stdout.strip():
                raise Fail("%s@%s: expected directory missing (git ls-tree): %s"
                           % (self.name, self.tag, prefix))
            names = sorted(os.path.basename(x) for x in r.stdout.split("\n") if x.strip())
        return [prefix.rstrip("/") + "/" + n for n in names if n.endswith(suffixes)]


# ----------------------------------------------------------------------------- masking
def mask_scanner(text):
    """Blank comments and the inside of string/char literals, keeping length and newlines.
    Stateful character scanner (primary)."""
    out = list(text)
    i, n = 0, len(text)
    while i < n:
        c = text[i]
        if c == "/" and i + 1 < n and text[i + 1] == "*":
            j = text.find("*/", i + 2)
            j = n if j < 0 else j + 2
            for k in range(i, j):
                if out[k] != "\n":
                    out[k] = " "
            i = j
        elif c == "/" and i + 1 < n and text[i + 1] == "/":
            j = text.find("\n", i)
            j = n if j < 0 else j
            for k in range(i, j):
                out[k] = " "
            i = j
        elif c in "\"'":
            j = i + 1
            while j < n and text[j] != c and text[j] != "\n":
                j += 2 if text[j] == "\\" else 1
            for k in range(i + 1, min(j, n)):
                if out[k] != "\n":
                    out[k] = " "
            i = j + 1
        else:
            i += 1
    return "".join(out)


_MASK_RE = re.compile(r"/\*.*?\*/|//[^\n]*|\"(?:\\.|[^\"\\\n])*\"|'(?:\\.|[^'\\\n])*'", re.S)


def mask_regex(text):
    """Independent masker (regex based), used by the self-check."""
    def blank(m):
        s = m.group(0)
        if s[0] in "\"'":
            return s[0] + re.sub(r"[^\n]", " ", s[1:-1]) + s[-1]
        return re.sub(r"[^\n]", " ", s)
    return _MASK_RE.sub(blank, text)


# ----------------------------------------------------------------------------- structure
def line_starts(text):
    starts = [0]
    for m in re.finditer("\n", text):
        starts.append(m.end())
    return starts


def lineno(starts, pos):
    lo, hi = 0, len(starts) - 1
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if starts[mid] <= pos:
            lo = mid
        else:
            hi = mid - 1
    return lo + 1


def define_names(lines):
    """Per line: name of the #define the line belongs to (with continuations), else None."""
    res = [None] * len(lines)
    cur = None
    for i, ln in enumerate(lines):
        m = re.match(r"\s*#\s*define\s+(\w+)", ln)
        if m:
            cur = m.group(1)
        if cur is not None:
            res[i] = cur
            if not ln.rstrip().endswith("\\"):
                cur = None
    return res


def functions(lines):
    """Kernel-style function spans: (name, start_line_idx_of_signature, open_idx, close_idx).
    A body opens with '{' in column 0 and closes with '}' in column 0."""
    funcs = []
    i, n = 0, len(lines)
    open_re = re.compile(r"\)\s*(__\w+\s*)*\{\s*$")
    while i < n:
        ln = lines[i]
        style_b = None   # index of the line that carries the opening brace after ')'
        if re.match(r"[A-Za-z_]", ln) and not re.match(r"(if|for|while|switch|else|do|return|typedef)\b", ln):
            for t in range(i, min(i + 7, n)):
                if "{" in lines[t] or ";" in lines[t]:
                    if open_re.search(lines[t]) and "=" not in " ".join(lines[i:t + 1]) \
                            and "(" in " ".join(lines[i:t + 1]):
                        style_b = t
                    break
        if ln.startswith("{") or style_b is not None:
            # signature: contiguous non-blank lines above, none of which is a preprocessor line
            # or a '}' line (style A: '{' alone in column 0); the lines from the first one up to
            # the line with the brace (style B: brace at the end of the last signature line)
            if style_b is not None:
                j = i - 1
                i = style_b
                sig = " ".join(lines[j + 1:i + 1])
            else:
                j = i - 1
                while j >= 0 and not lines[j].strip():
                    j -= 1
                while (j >= 0 and lines[j].strip() and not lines[j].lstrip().startswith("#")
                       and not lines[j].startswith("}") and not lines[j].rstrip().endswith(";")
                       and not lines[j].rstrip().endswith("{")):
                    j -= 1
                sig = " ".join(lines[j + 1:i])
            m = re.search(r"(\w+)\s*\(", sig)
            if not m and re.match(r"\s*(typedef\s+)?(struct|union|enum)\b", sig):
                k = i + 1
                while k < n and not lines[k].startswith("}"):
                    k += 1
                i = k + 1
                continue
            if not m:
                raise Fail("cannot resolve function name above line %d: %r" % (i + 1, sig[:80]))
            name = m.group(1)
            # the name is the identifier before the first '(' that is not an attribute/macro
            # prefix such as __printf( or __must_check
            for mm in re.finditer(r"(\w+)\s*\(", sig):
                if mm.group(1) not in ("__printf", "__attribute__", "__acquires", "__releases",
                                       "__must_hold", "__aligned", "__cold", "noinline"):
                    name = mm.group(1)
                    break
            k = i + 1
            while k < n and not lines[k].startswith("}"):
                k += 1
            if k >= n:
                raise Fail("unterminated function %s at line %d" % (name, i + 1))
            funcs.append((name, j + 1, i, k))
            i = k + 1
        else:
            i += 1
    return funcs


def match_paren(code, pos):
    """pos at '('; return index just after the matching ')' (code has strings blanked)."""
    depth = 0
    i, n = pos, len(code)
    while i < n:
        c = code[i]
        if c == "(":
            depth += 1
        elif c == ")":
            depth -= 1
            if depth == 0:
                return i + 1
        i += 1
    raise Fail("unbalanced parenthesis")


def split_args(call):
    """call = '( ... )' text; returns top-level arguments."""
    inner = call[1:-1]
    args, depth, cur = [], 0, []
    for c in inner:
        if c in "([{":
            depth += 1
        elif c in ")]}":
            depth -= 1
        if c == "," and depth == 0:
            args.append("".join(cur))
            cur = []
        else:
            cur.append(c)
    args.append("".join(cur))
    return [a.strip() for a in args]


class Timer:
    def __init__(self):
        self.t0 = time.time()

    def check_total(self):
        if time.time() - self.t0 > TOTAL_LIMIT:
            raise Fail("total time limit %ds exceeded" % TOTAL_LIMIT)


def clean_value(s):
    return re.sub(r"\s+", " ", s.replace("\t", " ")).strip()


# ----------------------------------------------------------------------------- scan
def scan_file(path, text, timer):
    """Return (rows, excluded) for one file.  rows: dicts with group, line, function, value."""
    t0 = time.time()
    code = mask_scanner(text)
    raw_lines = text.split("\n")
    lines = code.split("\n")
    starts = line_starts(code)
    dnames = define_names(lines)
    funcs = functions(lines) if path.endswith(".c") or path.endswith(".h") else []
    in_ext4 = path.startswith("fs/ext4/")
    in_jbd2 = path.startswith("fs/jbd2/")
    hits = []  # (pos, group)
    for group, rx in SIMPLE_PATTERNS:
        for m in re.finditer(rx, code):
            hits.append((m.start(), group, m.end()))
    for m in re.finditer(r"\bext4_msg\s*\(", code):
        end = match_paren(code, m.end() - 1)
        args = split_args(code[m.end() - 1:end])
        if len(args) >= 2 and re.fullmatch(r"KERN_(ERR|CRIT)", args[1]):
            hits.append((m.start(), "ext4_msg(%s)" % args[1], m.end()))
    if in_jbd2:
        for m in re.finditer(JBD2_EIO_RE, code):
            hits.append((m.start(), JBD2_EIO_GROUP, m.end()))
    hits.sort()

    def func_at(ln):  # ln is 1-based
        i = ln - 1
        for name, sig, op, cl in funcs:
            if sig <= i <= cl:
                return name, op, cl
        return None

    rows, excluded = [], []
    for pos, group, mend in hits:
        ln = lineno(starts, pos)
        li = ln - 1
        if group == "EXT4_ERR_*" and re.match(r"\s*#\s*define\s+EXT4_ERR_\w+", lines[li]):
            continue  # the err-code definitions are listed as their own group
        # definition of a reporter itself (macro or prototype): not a site
        dn = dnames[li]
        before = code[starts[li]:pos]
        if dn is not None and dn in REPORTER_NAMES and group != "EXT4_ERR_*":
            excluded.append((group, ln, "wrapper-macro-definition"))
            continue
        if re.match(PROTO_PREFIX_RE, before) and lines[li][:1] not in (" ", "\t", ""):
            excluded.append((group, ln, "prototype-or-definition"))
            continue
        f = func_at(ln)
        if group == JBD2_EIO_GROUP:
            if f is None:
                continue
            lo = max(f[1] + 1, li - JBD2_WINDOW)
            window = "\n".join(lines[lo:li + 1])
            lm = list(re.finditer(JBD2_LOG_RE, window))
            if not lm:
                continue
            logln = lo + window[:lm[-1].start()].count("\n") + 1
            note = "preceded by %s at line %d" % (lm[-1].group(1), logln)
        else:
            note = ""
        if f is not None:
            fname = f[0]
        elif dn is not None:
            fname = "#define " + dn
        else:
            fname = "<file-scope>"
        rows.append({"group": group, "line": ln, "function": fname,
                     "value": clean_value(raw_lines[li]), "notes": note})
    # validators
    validators = []
    for name, sig, op, cl in funcs:
        if not VALIDATOR_NAME_RE.search(name):
            continue
        sigtext = " ".join(lines[sig:op])
        before_name = sigtext[:sigtext.find(name)]
        if re.search(r"\bvoid\b", before_name) and "*" not in before_name:
            continue  # returns nothing: cannot return an error
        body = "\n".join(lines[op:cl + 1])
        evid = []
        nrows = sum(1 for r in rows if sig + 1 <= r["line"] <= cl + 1)
        if nrows:
            evid.append("%d reporting site(s)" % nrows)
        errs = sorted(set(re.findall(r"-\s*(EFSCORRUPTED|EFSBADCRC)\b", body)))
        if errs:
            evid.append("returns " + ",".join("-" + e for e in errs))
        if re.search(r"\breturn\s+false\s*;", body) and re.search(r"\bbool\b", before_name):
            evid.append("returns false")
        if re.search(r"csum_verify|verify_csum|csum_valid|check_csum|csum_check", name):
            evid.append("checksum verifier")
        if not evid:
            continue
        nl = next(k for k in range(sig, op) if re.search(r"\b" + re.escape(name) + r"\s*\(", lines[k]))
        validators.append({"function": name, "line": nl + 1,
                           "value": clean_value(" ".join(raw_lines[sig:op])),
                           "notes": "; ".join(evid)})
    if time.time() - t0 > PER_FILE_LIMIT:
        raise Fail("per-file time limit exceeded for %s" % path)
    timer.check_total()
    return rows, excluded, validators


# ----------------------------------------------------------------------------- self-check
def grep_count(masked_text, regex):
    """Count matches of an ERE-compatible pattern with Python's regex engine (a different
    engine and a different masker than the scanner)."""
    return len(re.findall(regex, masked_text))


def independent_counts(path, text):
    """Second count per group for one file: regex masking + grep -o over lines, a different
    path from the scanner above.  Reporter definitions are removed by a line-wise rule."""
    masked = mask_regex(text)
    mlines = masked.split("\n")
    dn = define_names(mlines)
    keep = []
    for i, ln in enumerate(mlines):
        if dn[i] in REPORTER_NAMES:
            ln_keep = ""
        elif re.match(r"^(extern\s+)?(static\s+)?(inline\s+)?(void|int|bool)\s+\w+\s*\(", ln):
            ln_keep = ""
        else:
            ln_keep = ln
        keep.append(ln_keep)
    body = "\n".join(keep)
    counts = {}
    for group, rx in SIMPLE_PATTERNS:
        grx = rx
        if group == "EXT4_ERR_*":
            # remove the err-code definitions line-wise
            b2 = "\n".join("" if re.match(r"\s*#\s*define\s+EXT4_ERR_", l) else l
                           for l in mlines)
            counts[group] = grep_count(b2, grx)
        else:
            counts[group] = grep_count(body, grx)
    # ext4_msg(..., KERN_ERR|KERN_CRIT: whole-call regex over the masked text
    for g in MSG_GROUPS:
        lvl = g[len("ext4_msg("):-1]
        n = 0
        for m in re.finditer(r"\bext4_msg\s*\(([^;{}]*?)\)\s*;", body, re.S):
            parts = m.group(1).split(",", 2)
            if len(parts) > 1 and parts[1].strip() == lvl:
                n += 1
        counts[g] = n
    return counts, mlines


def independent_jbd2_eio(mlines):
    n = 0
    for i, ln in enumerate(mlines):
        if not re.search(r"-\s*EIO\b", ln):
            continue
        lo = i
        while lo > 0 and i - lo < JBD2_WINDOW and not mlines[lo].startswith("{"):
            lo -= 1
        # inside a function body only
        j = i
        while j >= 0 and not mlines[j].startswith("{") and not mlines[j].startswith("}"):
            j -= 1
        if j < 0 or not mlines[j].startswith("{"):
            continue
        lo = max(lo, j + 1)
        if re.search(JBD2_LOG_RE, "\n".join(mlines[lo:i + 1])) or \
                re.search(JBD2_LOG_RE, "\n".join(mlines[lo:i])):
            n += 1
    return n


# ----------------------------------------------------------------------------- err codes
def linux_err_codes(src):
    path = "fs/ext4/ext4.h"
    text = src.read(path)
    rows = []
    for i, ln in enumerate(text.split("\n")):
        m = re.match(r"#define\s+(EXT4_ERR_\w+)\s+(\d+)\b", ln)
        if m:
            rows.append((m.group(1), m.group(2), "linux:%s:%d" % (path, i + 1), clean_value(ln)))
    cnt = len(re.findall(r"^#define\s+EXT4_ERR_", text, re.M))
    if cnt != len(rows):
        raise Fail("self-check: EXT4_ERR_ #define lines %d != rows %d" % (cnt, len(rows)))
    return rows


def e2fsprogs_err_codes(src):
    path = "lib/e2p/errcode.c"
    text = src.read(path)
    m = re.search(r"err_string\s*\[\s*\]\s*=\s*\{(.*?)\n\};", text, re.S)
    if not m:
        raise Fail("e2fsprogs: err_string table not found in %s" % path)
    body_start = m.start(1)
    first = lineno(line_starts(text), body_start)
    rows = []
    idx = 0
    for k, ln in enumerate(m.group(1).split("\n")):
        s = re.match(r'\s*"([A-Z0-9_]*)"\s*,\s*(?:/\*\s*(\d+)\s*\*/)?', ln)
        if not s:
            continue
        if s.group(1):
            if s.group(2) is not None and int(s.group(2)) != idx:
                raise Fail("e2fsprogs err_string index %d disagrees with comment %s"
                           % (idx, s.group(2)))
            rows.append((s.group(1), str(idx), "e2fsprogs:%s:%d" % (path, first + k),
                         clean_value(ln)))
        idx += 1
    cnt = len(re.findall(r'^\t"[A-Z0-9_]+",\s*/\*\s*\d+\s*\*/', text, re.M))
    if cnt != len(rows):
        raise Fail("self-check: e2fsprogs err_string entries %d != rows %d" % (cnt, len(rows)))
    return rows


# ----------------------------------------------------------------------------- main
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
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--src-root", default=os.environ.get("CORPUS_SRC")
                    or os.path.join(os.path.expanduser("~"), ".cache", "corpus-src"))
    ap.add_argument("--linux-tag", default=SOURCES["linux"])
    ap.add_argument("--e2fsprogs-tag", default=SOURCES["e2fsprogs"])
    ap.add_argument("--out", default=".corpus-work/ext4/lists/invariant/check-sites.tsv")
    ap.add_argument("--at-tag", action="append", default=[], metavar="NAME=TAG",
                    help="pin a source tag: linux=TAG or e2fsprogs=TAG (repeatable; overrides --linux-tag/--e2fsprogs-tag)")
    ap.add_argument("--stats", help="optional file for counts/self-check detail (text)")
    args = ap.parse_args()
    apply_at_tag(args, lambda m: (_ for _ in ()).throw(Fail(m)))
    timer = Timer()
    stats = []

    lx = Source(args.src_root, "linux", args.linux_tag)
    e2 = Source(args.src_root, "e2fsprogs", args.e2fsprogs_tag)
    for p in EXPECTED_FILES["linux"]:
        lx.read(p)
    for p in EXPECTED_FILES["e2fsprogs"]:
        e2.read(p)

    files = (lx.listdir("fs/ext4", (".c", ".h")) + lx.listdir("fs/jbd2", (".c",)))
    if len(files) < 30:
        raise Fail("only %d files under fs/ext4 and fs/jbd2" % len(files))

    all_rows, all_validators, all_excluded = [], [], []
    ind_counts = {}   # (file, group) -> independent count
    jbd2_ind = {}
    for path in files:
        text = lx.read(path)
        rows, excluded, vals = scan_file(path, text, timer)
        counts, mlines = independent_counts(path, text)
        for g, c in counts.items():
            ind_counts[(path, g)] = c
        if path.startswith("fs/jbd2/"):
            jbd2_ind[path] = independent_jbd2_eio(mlines)
        for r in rows:
            r["file"] = path
        for v in vals:
            v["file"] = path
        all_rows += rows
        all_validators += vals
        all_excluded += [(path,) + e for e in excluded]

    # --- items per function
    seq = {}
    out = []
    for r in sorted(all_rows, key=lambda r: (r["file"], r["line"], r["group"])):
        key = (r["file"], r["function"])
        seq[key] = seq.get(key, 0) + 1
        out.append((r["file"] + ":" + r["function"] + "#" + str(seq[key]), r["group"],
                    r["value"], "linux:%s:%d" % (r["file"], r["line"]), "text-only", r["notes"]))
    for v in all_validators:
        out.append((v["file"] + ":" + v["function"], "validator", v["value"],
                    "linux:%s:%d" % (v["file"], v["line"]), "text-only", v["notes"]))
    lin_codes = linux_err_codes(lx)
    e2_codes = e2fsprogs_err_codes(e2)
    for name, val, ref, _ in lin_codes:
        out.append((name, "err-code", val, ref, "text-only", ""))
    for name, val, ref, _ in e2_codes:
        out.append((name, "err-code", val, ref, "text-only",
                    "name as in the e2p err_string table; value is the table index"))

    # --- required groups present
    present = {}
    for it in out:
        present[it[1]] = present.get(it[1], 0) + 1
    for g in REQUIRED_GROUPS:
        if present.get(g, 0) == 0:
            raise Fail("no row for group %s: wrong tree or tag, or the extractor does not "
                       "understand this source form" % g)
    if present.get("err-code", 0) < 17 * 2 - 2:
        raise Fail("fewer err-code rows than expected")
    unresolved = [r for r in all_rows if r["function"] == "<file-scope>" and r["file"].endswith(".c")]
    if unresolved:
        raise Fail("sites without enclosing function or #define: %s" %
                   ", ".join("%s:%d" % (r["file"], r["line"]) for r in unresolved[:10]))

    # --- self-check
    got = {}
    for r in all_rows:
        if r["group"] == JBD2_EIO_GROUP:
            continue
        got[(r["file"], r["group"])] = got.get((r["file"], r["group"]), 0) + 1
    mism = []
    for k in sorted(set(got) | set(ind_counts)):
        a, b = got.get(k, 0), ind_counts.get(k, 0)
        if a != b:
            mism.append((k, a, b))
    jb_rows = {}
    for r in all_rows:
        if r["group"] == JBD2_EIO_GROUP:
            jb_rows[r["file"]] = jb_rows.get(r["file"], 0) + 1
    for p in sorted(set(jb_rows) | set(jbd2_ind)):
        if jb_rows.get(p, 0) != jbd2_ind.get(p, 0):
            mism.append(((p, JBD2_EIO_GROUP), jb_rows.get(p, 0), jbd2_ind.get(p, 0)))
    if mism:
        for k, a, b in mism:
            sys.stderr.write("self-check mismatch %s: rows=%d independent=%d\n" % (k, a, b))
        raise Fail("self-check failed: %d mismatches" % len(mism))

    out.sort(key=lambda t: (t[1], t[0]))
    out = [tuple(x.replace("\t", " ").replace("\n", " ") for x in it) for it in out]
    out = keyed_rows(out, lambda m: (_ for _ in ()).throw(Fail(m)))
    d = os.path.dirname(os.path.abspath(args.out))
    os.makedirs(d, exist_ok=True)
    with open(args.out, "w", encoding="utf-8", newline="\n") as f:
        f.write(HEADER)
        for it in out:
            f.write("\t".join(it) + "\n")

    # --- stats
    by_group = {}
    for it in out:
        by_group[it[1]] = by_group.get(it[1], 0) + 1
    stats.append("rows %d; files scanned %d; self-check PASS (%d (file,group) pairs compared)"
                 % (len(out), len(files), len(set(got) | set(ind_counts))))
    stats.append("rows per group:")
    for g in sorted(by_group):
        stats.append("  %s\t%d" % (g, by_group[g]))
    stats.append("rows per how: text-only %d, parsed 0" % len(out))
    ex = {}
    for e in all_excluded:
        ex[(e[3], e[1])] = ex.get((e[3], e[1]), 0) + 1
    stats.append("excluded matches (reporter's own definition, not a site): %d" % len(all_excluded))
    for (why, g), c in sorted(ex.items()):
        stats.append("  %s\t%s\t%d" % (why, g, c))
    defs = [r for r in all_rows if r["function"].startswith("#define ")]
    stats.append("sites inside other #define bodies: %d" % len(defs))
    for r in defs:
        stats.append("  %s:%d %s %s" % (r["file"], r["line"], r["function"], r["group"]))
    text = "\n".join(stats) + "\n"
    sys.stdout.write(text)
    if args.stats:
        with open(args.stats, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)


if __name__ == "__main__":
    try:
        main()
    except Fail as e:
        sys.stderr.write("check_sites.py: FAILED: %s\n" % e)
        sys.exit(2)
