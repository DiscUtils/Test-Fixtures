#!/usr/bin/env python3
"""reader_checks.py - list every site where the Linux FAT reader (fs/fat/*.c, fs/fat/fat.h) reports
corruption or refuses a value read from disk, plus the errors= mount option handling.

Run (from the repository root or from the skill folder):
    python reader_checks.py [--src-root DIR] [--at-tag linux=v7.3] \
        --out .corpus-work/fat/lists/invariant/reader-checks.tsv

Needs: Python 3.8+, and `git` when the tag is not a directory under <src-root>/linux/<tag> (then
files are read with `git show <tag>:<path>` from a checkout under <src-root>/linux/).  --src-root
defaults to $CORPUS_SRC, then ~/.cache/corpus-src.  --at-tag linux=TAG reads another release.

Rows (TSV header item group value key ref how notes; key = item|group|value, unique; how = call-site
for sites, table/define for errors-option rows):
  item  = message text (first string literal of a fat_fs_error*/fat_msg* call) or the returned error
          (-EIO, -EINVAL, -EUCLEAN)
  group = the enclosing function; errors-option for the errors= handling
  value = error | warn | refuse-mount | eio  (what the caller sees)
          error: fat_fs_error* (reports, then panics/remounts ro/continues per errors=), fat_msg KERN_ERR
          warn: fat_msg KERN_WARNING; refuse-mount: KERN_ERR or -E* inside fat_fill_super, fat_read_bpb,
          fat_read_static_bpb (the mount fails); eio: -EIO returned/assigned; -EINVAL/-EUCLEAN: error
Scope: every fat_fs_error / fat_fs_error_ratelimit / fat_msg / fat_msg_ratelimit (KERN_ERR, KERN_WARNING)
call in the reader files; -EIO/-EINVAL/-EUCLEAN tokens only inside the functions that read on-disk
structures (fat_fill_super, fat_read_bpb, fat_read_static_bpb, fat_ent_*, fat_get_cluster,
fat_search_long, fat_parse_long, fat_dir_empty, fat_subdirs, fat_get_dotdot_entry, fat_build_inode,
fat_fill_inode).  Text rule: function bodies open with `{` / close with `}` in column 0.

Exit non-zero on: missing expected file (at/after its REQUIRED_FROM tag), a function that cannot be
resolved, a self-check mismatch, an empty required group.  Before REQUIRED_FROM a missing file gives
one "not present at <tag>" row.
"""
import argparse
import os
import re
import subprocess
import sys

PINNED = {"linux": "v7.3"}
# file -> first tag at which it is required ("" = always)
REQUIRED_FROM = {
    "fs/fat/fat.h": "", "fs/fat/misc.c": "", "fs/fat/inode.c": "", "fs/fat/dir.c": "",
    "fs/fat/fatent.c": "", "fs/fat/cache.c": "", "fs/fat/file.c": "",
    "fs/fat/namei_msdos.c": "", "fs/fat/namei_vfat.c": "", "fs/fat/nfs.c": "",
}
EIO_FUNCS = re.compile(r"^(fat_fill_super|fat_read_bpb|fat_read_static_bpb|fat_ent_\w+|fat_get_cluster|"
                       r"fat_search_long|fat_parse_long|fat_dir_empty|fat_subdirs|"
                       r"fat_get_dotdot_entry|fat_build_inode|fat_fill_inode)$")
MOUNT_FUNCS = {"fat_fill_super", "fat_read_bpb", "fat_read_static_bpb"}
CALLS = ["fat_fs_error", "fat_fs_error_ratelimit", "fat_msg", "fat_msg_ratelimit"]
ERRNOS = ["EIO", "EINVAL", "EUCLEAN"]
HEADER = "item\tgroup\tvalue\tkey\tref\thow\tnotes\n"


class Fail(Exception):
    pass


def tagnum(t):
    m = re.match(r"v?(\d+)\.(\d+)", t)
    return (int(m.group(1)), int(m.group(2))) if m else (999, 0)


class Source:
    def __init__(self, root, name, tag):
        self.name, self.tag = name, tag
        self.dir = os.path.join(root, name, tag)
        if os.path.isdir(self.dir) and os.path.isdir(os.path.join(self.dir, "fs")):
            self.mode = "dir"
            return
        base = os.path.join(root, name)
        cands = []
        if os.path.isdir(base):
            cands = sorted(os.path.join(base, d) for d in os.listdir(base)
                           if os.path.exists(os.path.join(base, d, ".git")))
        if not cands:
            raise Fail("source %s: no directory %s and no git checkout under %s" % (name, self.dir, base))
        self.mode, self.git_dir = "git", cands[0]
        r = subprocess.run(["git", "-C", self.git_dir, "rev-parse", "--verify", "-q", tag + "^{commit}"],
                           capture_output=True, text=True)
        if r.returncode != 0:
            raise Fail("source %s: tag %s not in checkout %s" % (name, tag, self.git_dir))

    def read(self, path):
        """text, or None when the file does not exist at this tag"""
        if self.mode == "dir":
            p = os.path.join(self.dir, path)
            if not os.path.isfile(p):
                return None
            with open(p, "rb") as f:
                return f.read().decode("utf-8", "replace")
        r = subprocess.run(["git", "-C", self.git_dir, "show", "%s:%s" % (self.tag, path)], capture_output=True)
        return r.stdout.decode("utf-8", "replace") if r.returncode == 0 else None


def mask(text):
    """Blank comments; keep string contents (needed for messages) but record them separately.
    Returns code with comments blanked and strings kept; a second text with strings blanked too."""
    out = list(text)
    strs = list(text)
    i, n = 0, len(text)
    while i < n:
        c = text[i]
        if c == "/" and text[i + 1:i + 2] == "*":
            j = text.find("*/", i + 2)
            j = n if j < 0 else j + 2
            for k in range(i, j):
                if text[k] != "\n":
                    out[k] = strs[k] = " "
            i = j
        elif c == "/" and text[i + 1:i + 2] == "/":
            j = text.find("\n", i)
            j = n if j < 0 else j
            for k in range(i, j):
                out[k] = strs[k] = " "
            i = j
        elif c in "\"'":
            j = i + 1
            while j < n and text[j] != c and text[j] != "\n":
                j += 2 if text[j] == "\\" else 1
            for k in range(i + 1, min(j, n)):
                if text[k] != "\n":
                    strs[k] = " "
            i = j + 1
        else:
            i += 1
    return "".join(out), "".join(strs)


def functions(lines):
    """[(name, open_idx, close_idx)]: signature name = identifier before the first '(' in the
    signature lines above a column-0 '{'."""
    funcs = []
    i, n = 0, len(lines)
    while i < n:
        if lines[i].startswith("{"):
            j = i - 1
            while j >= 0 and lines[j].strip() and not lines[j].lstrip().startswith("#") \
                    and not lines[j].startswith("}") and not lines[j].rstrip().endswith(";"):
                j -= 1
            sig = " ".join(lines[j + 1:i])
            m = re.search(r"(\w+)\s*\(", sig)
            if not m:
                if re.match(r"\s*(typedef\s+)?(struct|union|enum)\b", sig) or not sig.strip():
                    k = i + 1
                    while k < n and not lines[k].startswith("}"):
                        k += 1
                    i = k + 1
                    continue
                raise Fail("cannot resolve function name above line %d: %r" % (i + 1, sig[:80]))
            k = i + 1
            while k < n and not lines[k].startswith("}"):
                k += 1
            if k >= n:
                raise Fail("unterminated function at line %d" % (i + 1))
            funcs.append((m.group(1), i, k))
            i = k + 1
        else:
            i += 1
    return funcs


def match_paren(code, pos):
    depth = 0
    for i in range(pos, len(code)):
        if code[i] == "(":
            depth += 1
        elif code[i] == ")":
            depth -= 1
            if depth == 0:
                return i + 1
    raise Fail("unbalanced parenthesis")


def split_args(call):
    inner, args, depth, cur, instr = call[1:-1], [], 0, [], False
    prev = ""
    for c in inner:
        if c == '"' and prev != "\\":
            instr = not instr
        if not instr:
            if c in "([{":
                depth += 1
            elif c in ")]}":
                depth -= 1
        if c == "," and depth == 0 and not instr:
            args.append("".join(cur)); cur = []
        else:
            cur.append(c)
        prev = c
    args.append("".join(cur))
    return [a.strip() for a in args]


def literal_text(arg_text):
    """concatenate the string literals in text; escapes kept as written"""
    parts = re.findall(r'"((?:\\.|[^"\\])*)"', arg_text)
    return re.sub(r"\s+", " ", "".join(parts)).strip()


def lineno_of(starts, pos):
    lo, hi = 0, len(starts) - 1
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if starts[mid] <= pos:
            lo = mid
        else:
            hi = mid - 1
    return lo + 1


def scan(path, text):
    code, scode = mask(text)
    lines = scode.split("\n")
    starts = [0] + [m.end() for m in re.finditer("\n", scode)]
    funcs = functions(lines) if path.endswith(".c") else []

    def func_at(ln):
        for name, op, cl in funcs:
            if op - 8 <= ln - 1 <= cl and (ln - 1 >= op or True) and op <= ln - 1 <= cl:
                return name
        return None

    rows = []  # dicts
    for m in re.finditer(r"\b(fat_fs_error_ratelimit|fat_fs_error|fat_msg_ratelimit|fat_msg)\s*\(", scode):
        name = m.group(1)
        ln = lineno_of(starts, m.start())
        lstart = starts[ln - 1]
        if re.match(r"\s*#\s*define\b", scode[lstart:m.start() + 20]) or \
                re.match(r"^\s*(extern\s+)?(static\s+)?(inline\s+)?(void|int|bool)\s+$", scode[lstart:m.start()]):
            continue  # macro definition or prototype
        end = match_paren(code, m.end() - 1)
        args = split_args(code[m.end() - 1:end])
        fn = func_at(ln)
        if fn is None:
            if path == "fs/fat/fat.h":
                continue  # reporter wrapper macros (fat_msg_ratelimit calls fat_msg)
            raise Fail("site without enclosing function: %s:%d" % (path, ln))
        if name.startswith("fat_fs_error"):
            level, msgarg = "KERN_ERR", args[1:2] if len(args) > 1 else [""]
            val = "error"
        else:
            level = args[1] if len(args) > 1 else ""
            if level not in ("KERN_ERR", "KERN_WARNING"):
                continue
            msgarg = args[2:3] if len(args) > 2 else [""]
            val = "warn" if level == "KERN_WARNING" else "error"
        if fn in MOUNT_FUNCS and val == "error":
            val = "refuse-mount"
        if fn == "__fat_fs_error":
            continue  # reporter internals: listed as errors-option rows
        # message: string literals from the message argument(s) through the end of the call
        k = 2 if name.startswith("fat_msg") else 1
        body = code[m.end() - 1:end]
        a_pos = body.find(args[k]) if len(args) > k else -1
        msg = literal_text(body[a_pos:]) if a_pos >= 0 else ""
        # only the format argument (first literal run): cut at the first top-level comma after it
        fm = split_args("(" + body[a_pos:-1] + ")") if a_pos >= 0 else [""]
        msg = literal_text(fm[0])
        rows.append({"file": path, "line": ln, "func": fn, "call": name, "item": msg or "(no literal)",
                     "value": val, "kind": "call", "notes": "%s%s" % (name, "" if name.startswith("fat_fs") else "(%s)" % level)})
    for func, op, cl in funcs:
        if not EIO_FUNCS.match(func):
            continue
        for i in range(op, cl + 1):
            for m in re.finditer(r"-\s*(EIO|EINVAL|EUCLEAN)\b", lines[i]):
                e = m.group(1)
                val = "eio" if e == "EIO" else ("refuse-mount" if func in MOUNT_FUNCS else "error")
                rows.append({"file": path, "line": i + 1, "func": func, "call": "-" + e, "item": "-" + e,
                             "value": val, "kind": "errno", "notes": lines[i].strip()})
    return rows, lines, funcs


def independent_counts(path, text):
    """Second count: per-line regex over comment-stripped text with no function resolution for the
    calls (excluding definitions/prototypes/__fat_fs_error body) and column-0 brace walking for -E."""
    stripped = re.sub(r"/\*.*?\*/", lambda m: re.sub(r"[^\n]", " ", m.group(0)), text, flags=re.S)
    stripped = re.sub(r"//[^\n]*", "", stripped)
    ls = stripped.split("\n")
    calls = 0
    for i, ln in enumerate(ls):
        if re.match(r"\s*#\s*define\b", ln) or re.match(r"^(void|int)\s+_*fat_(fs_error|msg)", ln):
            continue
        for m in re.finditer(r"\b(fat_fs_error_ratelimit|fat_fs_error|fat_msg_ratelimit|fat_msg)\s*\(", ln):
            if m.group(1).startswith("fat_fs_error"):
                calls += 1
            else:
                # level may sit on this line or the next two
                w = " ".join(ls[i:i + 3])[m.start():]
                if re.match(r"\w+\s*\(\s*[^,]+,\s*KERN_(ERR|WARNING)\b", w):
                    calls += 1
    # remove the sites inside __fat_fs_error (misc.c)
    if path.endswith("misc.c"):
        a = next((i for i, l in enumerate(ls) if l.startswith("void __fat_fs_error")), None)
        if a is not None:
            b = next(i for i in range(a, len(ls)) if ls[i].startswith("}"))
            for i in range(a, b + 1):
                for m in re.finditer(r"\bfat_msg\s*\(", ls[i]):
                    calls -= 1
    errs = 0
    cur = pend = None
    for ln in ls:
        if cur is None:
            m = re.match(r"^(?:\w[\w\s\*]*?)\b(\w+)\s*\(", ln)
            if ln[:1].isalpha() and m:
                pend = m.group(1)
            if ln.startswith("{"):
                cur = pend
        elif ln.startswith("}"):
            cur = None
        if cur and EIO_FUNCS.match(cur):
            errs += len(re.findall(r"-\s*(?:EIO|EINVAL|EUCLEAN)\b", ln))
    return calls, errs


def keyed(rows):
    out, seen = [], set()
    for r in rows:
        if any(c in x for x in r[:3] for c in "\t\n\r"):
            raise Fail("tab/newline in item/group/value: %r" % (r[:3],))
        key = "%s|%s|%s" % r[:3]
        if key in seen:
            raise Fail("duplicate key %s" % key)
        seen.add(key)
        out.append(r[:3] + (key,) + r[3:])
    return out


def errors_option(srcs, lx, tag):
    """errors= option rows: values table, default, handler"""
    rows = []
    t_inode, t_fat, t_misc = srcs.get("fs/fat/inode.c"), srcs.get("fs/fat/fat.h"), srcs.get("fs/fat/misc.c")
    if t_inode is None or t_fat is None or t_misc is None:
        return [("errors=", "errors-option", "not present at " + tag, "linux:fs/fat/inode.c:0", "table", "")]
    lines = t_inode.split("\n")
    consts = {m.group(1): (m.group(2), i + 1) for i, l in enumerate(t_fat.split("\n"))
              for m in [re.match(r"#define\s+(FAT_ERRORS_\w+)\s+(\d+)", l)] if m}
    if len(consts) != 3:
        raise Fail("FAT_ERRORS_* defines: %d != 3" % len(consts))
    names = {}
    for i, l in enumerate(lines):
        m = re.match(r'\s*\{\s*"(continue|panic|remount-ro)"\s*,\s*(FAT_ERRORS_\w+)\s*\}', l)          # >= v6.x table
        if m:
            names[m.group(1)] = (m.group(2), i + 1)
        m = re.match(r'\s*\{\s*Opt_err_(\w+)\s*,\s*"errors=(continue|panic|remount-ro)"', l)            # old match_table
        if m:
            names[m.group(2)] = ("Opt_err_" + m.group(1), i + 1)
    for i, l in enumerate(lines):
        m = re.search(r'"errors=(continue|panic|remount-ro)"', l)
        if m and m.group(1) not in names:
            names[m.group(1)] = ("Opt_err_*", i + 1)
    if len(names) != 3:
        raise Fail("errors= values found: %s (want 3)" % sorted(names))
    h = {"panic": "__fat_fs_error calls panic() after reporting",
         "remount-ro": "__fat_fs_error sets SB_RDONLY (once) after reporting; the default",
         "continue": "__fat_fs_error only reports; nothing else happens"}
    ml = t_misc.split("\n")
    handler = {}
    for i, l in enumerate(ml):
        if re.search(r"errors\s*==\s*FAT_ERRORS_PANIC", l):
            handler["panic"] = i + 1
        if re.search(r"errors\s*==\s*FAT_ERRORS_RO", l):
            handler["remount-ro"] = i + 1
    if set(handler) != {"panic", "remount-ro"}:
        raise Fail("__fat_fs_error branches not found in misc.c: %s" % sorted(handler))
    for v in ("continue", "panic", "remount-ro"):
        sym, ln = names[v]
        rows.append(("errors=" + v, "errors-option", v, "linux:fs/fat/inode.c:%d" % ln, "table",
                     "%s (%s=%s, fat.h:%d); %s" % (sym, sym if sym.startswith("FAT_") else "", consts.get(sym, ("?",))[0], consts[
                         {"continue": "FAT_ERRORS_CONT", "panic": "FAT_ERRORS_PANIC", "remount-ro": "FAT_ERRORS_RO"}[v]][1], h[v])))
        if v in handler:
            rows.append(("errors=" + v + " handler", "errors-option", v, "linux:fs/fat/misc.c:%d" % handler[v], "table", h[v]))
    d = [i + 1 for i, l in enumerate(lines) if re.search(r"opts->errors\s*=\s*FAT_ERRORS_RO\s*;", l)]
    if not d:
        raise Fail("default errors= assignment not found in inode.c")
    rows.append(("errors= default", "errors-option", "remount-ro", "linux:fs/fat/inode.c:%d" % d[0], "table",
                 "fat_parse_options default FAT_ERRORS_RO"))
    return rows


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--src-root", default=os.environ.get("CORPUS_SRC")
                    or os.path.join(os.path.expanduser("~"), ".cache", "corpus-src"))
    ap.add_argument("--out", default=".corpus-work/fat/lists/invariant/reader-checks.tsv")
    ap.add_argument("--at-tag", action="append", default=[], metavar="NAME=TAG")
    ap.add_argument("--stats", help="optional stats file")
    a = ap.parse_args()
    tag = PINNED["linux"]
    for spec in a.at_tag:
        n, _, t = spec.partition("=")
        if n != "linux" or not t:
            raise Fail("--at-tag wants linux=TAG, got %r" % spec)
        tag = t
    lx = Source(a.src_root, "linux", tag)
    files = sorted(f for f in REQUIRED_FROM if f.endswith(".c"))
    texts, out_rows, absent = {}, [], []
    for f in sorted(REQUIRED_FROM):
        t = lx.read(f)
        if t is None:
            req = REQUIRED_FROM[f]
            if req == "" or tagnum(tag) >= tagnum(req):
                absent.append(f)
            continue
        texts[f] = t
    if absent and tag == PINNED["linux"]:
        raise Fail("expected file(s) missing at %s: %s" % (tag, ", ".join(absent)))
    allrows, ind_calls, ind_errs = [], 0, 0
    for f in files:
        if f not in texts:
            continue
        rows, _, _ = scan(f, texts[f])
        allrows += rows
        c, e = independent_counts(f, texts[f])
        ind_calls += c
        ind_errs += e
    got_calls = sum(1 for r in allrows if r["kind"] == "call")
    got_errs = sum(1 for r in allrows if r["kind"] == "errno")
    if (got_calls, got_errs) != (ind_calls, ind_errs):
        raise Fail("self-check mismatch: calls %d vs %d, errno %d vs %d" % (got_calls, ind_calls, got_errs, ind_errs))
    # fat.h wrapper-only check: fat.h must define the reporters
    if "fs/fat/fat.h" in texts and not re.search(r"define\s+fat_fs_error\b", texts["fs/fat/fat.h"]):
        raise Fail("fat.h does not define fat_fs_error")
    if tag == PINNED["linux"]:
        need = {"call": "fat_fs_error", "errno": "-EIO"}
        have = {r["call"] for r in allrows}
        for g in ("fat_fs_error", "fat_fs_error_ratelimit", "fat_msg", "-EIO", "-EINVAL"):
            if g not in have:
                raise Fail("no rows for %s at the pinned tag" % g)
    seq = {}
    for r in sorted(allrows, key=lambda r: (r["file"], r["line"])):
        out_rows.append((r["item"], r["func"], r["value"], "linux:%s:%d" % (r["file"], r["line"]),
                         "call-site", r["notes"]))
    opt = errors_option(texts, lx, tag)
    out_rows += opt
    for f in absent:
        out_rows.append((f, "not-present", "not present at " + tag, "linux:%s:0" % f, "call-site", ""))
    # disambiguate repeated (item, group, value) with a line suffix in item
    cnt = {}
    for r in out_rows:
        cnt[r[:3]] = cnt.get(r[:3], 0) + 1
    fixed = []
    for r in out_rows:
        if cnt[r[:3]] > 1:
            ln = r[3].rsplit(":", 1)[1]
            r = (r[0] + " @" + r[3].split(":", 1)[1].rsplit(":", 1)[0].replace("fs/fat/", "") + ":" + ln,) + r[1:]
        fixed.append(tuple(x.replace("\t", " ").replace("\n", " ") for x in r))
    final = keyed(sorted(fixed, key=lambda r: (r[1], r[3])))
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with open(a.out, "w", encoding="utf-8", newline="\n") as f:
        f.write(HEADER)
        for r in final:
            f.write("\t".join(r) + "\n")
    by = {}
    for r in final:
        by[r[2]] = by.get(r[2], 0) + 1
    s = "rows %d (calls %d, errno %d, errors-option %d, absent %d); self-check PASS (calls %d=%d, errno %d=%d)\n" % (
        len(final), got_calls, got_errs, len(opt), len(absent), got_calls, ind_calls, got_errs, ind_errs)
    s += "by value: " + ", ".join("%s %d" % kv for kv in sorted(by.items())) + "\n"
    sys.stdout.write(s)
    if a.stats:
        with open(a.stats, "w", encoding="utf-8", newline="\n") as f:
            f.write(s)


if __name__ == "__main__":
    try:
        main()
    except Fail as e:
        sys.stderr.write("reader_checks.py: FAILED: %s\n" % e)
        sys.exit(2)
