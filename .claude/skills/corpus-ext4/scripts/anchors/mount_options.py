#!/usr/bin/env python3
"""Extract the ext4 mount-option anchor list (corpus-discover step 2).

Run:   python -I mount_options.py [--src-root DIR] [--linux-tag v7.3]
                                  [--e2fsprogs-tag v1.47.4] --out mount-options.tsv
Needs: Python 3.8+, git on PATH (only when the requested tag is not the checked-out tree).
       No third-party packages. The tables are macro-driven initializers whose headers need a
       full kernel configuration, so they are read with a comment- and string-aware tokenizer
       (brace and paren matching), not libclang. Rows from that structural read are `parsed`;
       rows from single-line `#define` matching are `text-only`.
Source root: <root>/linux/<tag> and <root>/e2fsprogs/<tag>; --src-root defaults to $CORPUS_SRC or
       ~/.cache/corpus-src. If <root>/<name>/<tag> does not exist, or is a checkout of another
       tag, files are read with `git show <tag>:<path>` from any checkout under <root>/<name>/.
Output shape (all four recipe lists): header `item<TAB>group<TAB>value<TAB>key<TAB>ref<TAB>how<TAB>notes`; key is the full
item|group|value and unique in the list (rows that share a key are merged, the others' refs go to the notes, and each merge is
reported on stderr as "DUPLICATE KEY merged"). `--at-tag TAG` reruns at another tag (a v1.* tag is an e2fsprogs tag, any other a
linux tag; `linux=TAG,e2fsprogs=TAG` sets both) and overrides --linux-tag / --e2fsprogs-tag. Every input has a "required from"
tag (REQUIRED_FROM): before it a missing input gives one `not-present` row (empty ref, how `absent`), from it on a failure.

Exit:  0 ok; non-zero on any missing file, table, enum, parse problem, timeout or self-check
       mismatch. Nothing is written to --out unless every check passes.
Vocabulary rows: the option table rows are written as mount|<option>|<kind> and mount|<option>|<enum value> (data=journal is
       mount|data|journal); the other groups keep their symbol as item.
Forms: `ext4_param_specs[]` (fs_parser, kernel >= 5.x) and the older `match_table_t tokens`
       table are both detected. The older form has no `ext4_mount_opts[]` table (flag mapping
       sits in a switch in parse_options), so a run at an older tag fails loudly there.
"""
import argparse
import os
import re
import subprocess
import sys
import threading
import time

TOTAL_LIMIT = 600
FILE_LIMIT = 60


class Fail(Exception):
    pass


class Absent(Fail):
    """An input that does not exist yet at the tag (before the tag it is required from)."""
    def __init__(self, source, path, tag, since):
        super().__init__("%s:%s is not present at %s (required from %s)" % (source, path, tag, since))
        self.source, self.path, self.tag, self.since = source, path, tag, since


# (source, input) -> tag from which it is required (first release that has it; probed with git cat-file on the checkouts).
# Before that tag a missing input gives one not-present row; from it on it is a failure. The Opt_* parameter tables of
# super.c have another form before the fs_parser conversion (a `tokens[]` table): that is a parse failure, never "absent".
REQUIRED_FROM = {
    ("linux", "fs/ext4/super.c"): "v2.6.19",
    ("linux", "fs/ext4/ext4.h"): "v2.6.26",
    ("e2fsprogs", "lib/ext2fs/ext2_fs.h"): "v1.40",
    ("e2fsprogs", "lib/e2p/mntopts.c"): "v1.40",
}


def watchdog(limit, what):
    def boom():
        sys.stderr.write("FAIL: timeout of %ds exceeded: %s\n" % (limit, what))
        sys.stderr.flush()
        os._exit(4)
    t = threading.Timer(limit, boom)
    t.daemon = True
    t.start()
    return t


class Source:
    def __init__(self, root, name, tag):
        self.root, self.name, self.tag = root, name, tag
        base = os.path.join(root, name)
        if not os.path.isdir(base):
            raise Fail("source directory missing: %s" % base)
        self.tree = os.path.join(base, tag)
        self.git = None
        if os.path.isdir(self.tree) and not os.path.isdir(os.path.join(self.tree, ".git")):
            self.mode = "tree"
            return
        self.mode = "tree"
        if os.path.isdir(self.tree):
            # a git checkout: it is at the tag only if HEAD is that tag
            r = subprocess.run(["git", "-C", self.tree, "rev-parse", "HEAD", tag + "^{commit}"],
                               capture_output=True, text=True)
            lines = r.stdout.split()
            if r.returncode == 0 and len(lines) == 2 and lines[0] == lines[1]:
                self.git = self.tree    # a sparse checkout of this tag: a file outside its worktree is read with git show
                return
        self.mode = "git"
        for d in sorted(os.listdir(base)):
            p = os.path.join(base, d)
            if os.path.isdir(os.path.join(p, ".git")):
                r = subprocess.run(["git", "-C", p, "rev-parse", "--verify", "-q", tag + "^{commit}"],
                                   capture_output=True, text=True)
                if r.returncode == 0:
                    self.git = p
                    break
        if not self.git:
            raise Fail("tag %s not found under %s (no tree, no git checkout with it)" % (tag, base))

    def missing(self, path, msg):
        since = REQUIRED_FROM.get((self.name, path))
        if since is not None and not required_at(self.tag, since):
            return Absent(self.name, path, self.tag, since)
        return Fail(msg + (" (required from %s)" % since if since else " (not a declared input)"))

    def read(self, path):
        t0 = time.time()
        data = None
        if self.mode == "tree":
            fp = os.path.join(self.tree, path)
            if os.path.isfile(fp):
                with open(fp, "rb") as f:
                    data = f.read()
            elif not self.git:
                raise self.missing(path, "expected file missing: %s:%s at %s" % (self.name, path, self.tag))
        if data is None:
            r = subprocess.run(["git", "-C", self.git, "show", "%s:%s" % (self.tag, path)],
                               capture_output=True)
            if r.returncode != 0:
                raise self.missing(path, "expected file missing: %s:%s at %s (%s)" %
                                   (self.name, path, self.tag, r.stderr.decode("latin-1").strip()))
            data = r.stdout
        if time.time() - t0 > FILE_LIMIT:
            raise Fail("read of %s exceeded %ds" % (path, FILE_LIMIT))
        return data.decode("latin-1").replace("\r\n", "\n")

    def listdir(self, d):
        if self.mode == "tree" and not self.git:
            p = os.path.join(self.tree, d)
            if not os.path.isdir(p):
                raise Fail("expected directory missing: %s:%s" % (self.name, d))
            return sorted(os.listdir(p))
        r = subprocess.run(["git", "-C", self.git, "ls-tree", "--name-only", self.tag, d.rstrip("/") + "/"],
                           capture_output=True, text=True)
        if r.returncode != 0 or not r.stdout.strip():
            raise Fail("expected directory missing: %s:%s at %s" % (self.name, d, self.tag))
        return sorted(os.path.basename(x) for x in r.stdout.split("\n") if x)


def mask(text):
    """Blank comments and string/char literal contents, keep newlines and length."""
    out = []
    i, n = 0, len(text)
    while i < n:
        c = text[i]
        if c == "/" and i + 1 < n and text[i + 1] == "*":
            j = text.find("*/", i + 2)
            if j < 0:
                raise Fail("unterminated comment")
            seg = text[i:j + 2]
            out.append("".join(ch if ch == "\n" else " " for ch in seg))
            i = j + 2
        elif c == "/" and i + 1 < n and text[i + 1] == "/":
            j = text.find("\n", i)
            if j < 0:
                j = n
            out.append(" " * (j - i))
            i = j
        elif c == '"' or c == "'":
            j = i + 1
            while j < n and text[j] != c:
                if text[j] == "\\":
                    j += 1
                if j < n and text[j] == "\n":
                    raise Fail("unterminated literal near offset %d" % i)
                j += 1
            out.append(c + "".join("_" if ch != "\n" else ch for ch in text[i + 1:j]) + c)
            i = j + 1
        else:
            out.append(c)
            i += 1
    return "".join(out)


def keep_strings(masked, raw):
    """Return masked text with string literal contents restored from raw (same length)."""
    out = list(masked)
    i, n = 0, len(masked)
    while i < n:
        c = masked[i]
        if c == '"':
            j = i + 1
            while j < n and masked[j] != '"':
                j += 1
            out[i + 1:j] = raw[i + 1:j]
            i = j + 1
        else:
            i += 1
    return "".join(out)


def cond_map(masked):
    """Per line number (1-based): list of enclosing preprocessor conditions."""
    stack, res = [], {}
    for ln, line in enumerate(masked.split("\n"), 1):
        m = re.match(r"\s*#\s*(if|ifdef|ifndef|elif|else|endif)\b\s*(.*)", line)
        if m:
            kw, arg = m.group(1), m.group(2).strip()
            if kw == "if":
                stack.append(arg)
            elif kw == "ifdef":
                stack.append(arg)
            elif kw == "ifndef":
                stack.append("!" + arg)
            elif kw == "elif":
                if not stack:
                    raise Fail("#elif without #if at line %d" % ln)
                stack[-1] = "(else) " + arg
            elif kw == "else":
                if not stack:
                    raise Fail("#else without #if at line %d" % ln)
                stack[-1] = "!(" + stack[-1] + ")"
            else:
                if not stack:
                    raise Fail("#endif without #if at line %d" % ln)
                stack.pop()
        res[ln] = list(stack)
    if stack:
        raise Fail("unterminated #if at end of file")
    return res


def match_close(s, i, open_c, close_c):
    depth = 0
    n = len(s)
    while i < n:
        c = s[i]
        if c == open_c:
            depth += 1
        elif c == close_c:
            depth -= 1
            if depth == 0:
                return i
        i += 1
    raise Fail("unbalanced %s at offset" % open_c)


def split_top(s, sep=","):
    parts, depth, cur = [], 0, []
    for c in s:
        if c in "({[":
            depth += 1
        elif c in ")}]":
            depth -= 1
        if c == sep and depth == 0:
            parts.append("".join(cur))
            cur = []
        else:
            cur.append(c)
    parts.append("".join(cur))
    return [p.strip() for p in parts]


def lineno(text, off):
    return text.count("\n", 0, off) + 1


def norm(s):
    return re.sub(r"\s+", " ", s).strip()


def strip_directives(body):
    """Blank preprocessor directive lines inside a table body (length and newlines kept)."""
    return re.sub(r"(?m)^[ \t]*#.*$", lambda m: " " * len(m.group(0)), body)


def table_region(masked, decl_re, what):
    m = re.search(decl_re, masked)
    if not m:
        return None
    b = masked.index("{", m.end() - 1) if masked[m.end() - 1] != "{" else m.end() - 1
    e = match_close(masked, b, "{", "}")
    return b, e


class Rows:
    def __init__(self):
        self.rows = []
        self.keys = set()

    def add(self, item, group, value, ref, how, notes=""):
        key = (item, group, value, ref)
        if key in self.keys:
            raise Fail("duplicate row %r" % (key,))
        self.keys.add(key)
        for f in (item, group, ref, how):
            if not f or "\t" in f or "\n" in f:
                raise Fail("bad field %r" % f)
        value = norm(value)
        notes = norm(notes)
        self.rows.append((item, group, value, ref, how, notes))


def with_cond(notes, conds):
    c = [x for x in conds if x != "!_EXT4_H"]
    if c:
        return (notes + "; " if notes else "") + "only when " + " and ".join(c)
    return notes


# ---------------------------------------------------------------- linux
def linux_rows(src, R, report):
    P_SUPER, P_EXT4H = "fs/ext4/super.c", "fs/ext4/ext4.h"
    raw = src.read(P_SUPER)
    masked = mask(raw)
    cmap = cond_map(masked)
    withstr = keep_strings(masked, raw)
    ref = lambda ln: "linux:%s:%d" % (P_SUPER, ln)

    # Opt_* enum
    em = None
    for m in re.finditer(r"\benum\s*\{", masked):
        e = match_close(masked, m.end() - 1, "{", "}")
        if re.search(r"\bOpt_err\b", masked[m.end():e]):
            em = (m.end(), e)
            break
    if not em:
        raise Fail("Opt_* enum (containing Opt_err) not found in %s" % P_SUPER)
    enum_members = {}
    for mm in re.finditer(r"\bOpt_\w+", masked[em[0]:em[1]]):
        enum_members.setdefault(mm.group(0), lineno(masked, em[0] + mm.start()))
    if not enum_members:
        raise Fail("Opt_* enum is empty")

    used = set()
    n_param_rows = 0

    # constant tables (fs_parser form)
    ctabs = {}
    for m in re.finditer(r"static\s+const\s+struct\s+constant_table\s+(\w+)\s*\[\s*\]\s*=\s*\{", masked):
        e = match_close(masked, m.end() - 1, "{", "}")
        ents = []
        for em_ in re.finditer(r"\{\s*\"", withstr[m.end():e]):
            pass
        body = withstr[m.end():e]
        for em_ in re.finditer(r"\{\s*\"([^\"]*)\"\s*,\s*([^}]*?)\s*\}", body):
            ents.append((em_.group(1), norm(em_.group(2)), lineno(withstr, m.end() + em_.start())))
        ctabs[m.group(1)] = ents

    specs = table_region(masked, r"\bext4_param_specs\s*\[\s*\]\s*=\s*\{", "ext4_param_specs")
    if specs:
        form = "fs_parser"
        b, e = specs
        body = strip_directives(withstr[b + 1:e])
        base = b + 1
        count_text = len(re.findall(r"(?m)^[ \t]*fsparam_\w+", body))
        pos = 0
        entries = []
        for m in re.finditer(r"\bfsparam_(\w+)\b", body):
            ps = body.index("(", m.end()) if re.match(r"\s*\(", body[m.end():]) else None
            if ps is None:
                raise Fail("fsparam_%s without argument list at line %d" % (m.group(1), lineno(withstr, base + m.start())))
            pe = match_close(body, ps, "(", ")")
            args = split_top(body[ps + 1:pe])
            entries.append((m.group(1), args, lineno(withstr, base + m.start())))
        for typ, args, ln in entries:
            if len(args) < 2:
                raise Fail("fsparam_%s with %d args at line %d" % (typ, len(args), ln))
            nm = re.fullmatch(r'"([^"]+)"', args[0])
            if not nm:
                raise Fail("fsparam_%s first argument is not a string at line %d: %r" % (typ, ln, args[0]))
            tok = args[1]
            if not re.fullmatch(r"Opt_\w+", tok):
                raise Fail("token %r at line %d is not Opt_*" % (tok, ln))
            if tok not in enum_members:
                raise Fail("token %s (line %d) is not a member of the Opt_ enum" % (tok, ln))
            used.add(tok)
            val = "%s:%s" % (typ, tok)
            extra = ""
            if typ == "enum":
                if len(args) < 3 or args[2] not in ctabs:
                    raise Fail("enum option at line %d has no known constant_table: %r" % (ln, args[2:] ))
                val += ":" + args[2]
            conds = [c for c in cmap[ln]]
            R.add(nm.group(1), "fs_param", val, ref(ln), "parsed", with_cond(extra, conds))
            n_param_rows += 1
            if typ == "enum":
                for (k, v, kl) in ctabs[args[2]]:
                    R.add("%s=%s" % (nm.group(1), k), "fs_param_enum", v, ref(kl), "parsed",
                          "constant_table %s" % args[2])
                    for t in re.findall(r"\bOpt_\w+", v):
                        used.add(t)
        if count_text != n_param_rows:
            raise Fail("self-check: %d fsparam_ line starts vs %d rows" % (count_text, n_param_rows))
        report.append("self-check fs_param: %d line-start fsparam_ entries == %d rows" % (count_text, n_param_rows))
    else:
        tb = table_region(masked, r"\bmatch_table_t\s+tokens\s*=\s*\{", "tokens")
        if not tb:
            raise Fail("neither ext4_param_specs[] nor match_table_t tokens found in %s" % P_SUPER)
        form = "tokens"
        b, e = tb
        body = strip_directives(withstr[b + 1:e])
        base = b + 1
        count_text = len(re.findall(r"(?m)^[ \t]*\{\s*Opt_\w+\s*,\s*\"", body))
        n = 0
        for m in re.finditer(r"\{\s*(Opt_\w+)\s*,\s*(\"[^\"]*\"|NULL)\s*\}", body):
            ln = lineno(withstr, base + m.start())
            tok, pat = m.group(1), m.group(2)
            if pat == "NULL":
                continue
            if tok not in enum_members:
                raise Fail("token %s (line %d) not in Opt_ enum" % (tok, ln))
            used.add(tok)
            pat = pat.strip('"')
            R.add(pat, "fs_param", "pattern:%s" % tok, ref(ln), "parsed",
                  with_cond("tokens[] pattern form (match_table_t)", cmap[ln]))
            n += 1
        if n != count_text:
            raise Fail("self-check: %d tokens[] line starts vs %d rows" % (count_text, n))
        report.append("self-check fs_param (tokens form): %d == %d" % (count_text, n))

    # ext4_mount_opts[]
    mo = table_region(masked, r"\}\s*ext4_mount_opts\s*\[\s*\]\s*=\s*\{", "ext4_mount_opts")
    if not mo:
        # Before the ext4_mount_opts[] table (v3.5) the option-to-flag mapping is a switch in parse_options.
        print("SKIP: no ext4_mount_opts[] table in %s at %s (form: %s; the option-to-flag mapping is a switch in "
              "parse_options at this tag): group mount_opts not written" % (P_SUPER, src.tag, form), file=sys.stderr)
        report.append("mount_opts: no table at this tag, group not written")
    else:
        b, e = mo
        body = strip_directives(masked[b + 1:e])
        base = b + 1
        count_text = len(re.findall(r"(?m)^[ \t]*\{\s*Opt_\w+", body))
        n = 0
        sentinel = 0
        pos = 0
        while True:
            i = body.find("{", pos)
            if i < 0:
                break
            j = match_close(body, i, "{", "}")
            args = split_top(body[i + 1:j])
            ln = lineno(masked, base + i)
            pos = j + 1
            if len(args) != 3:
                raise Fail("ext4_mount_opts entry with %d fields at line %d" % (len(args), ln))
            tok, flag, mflags = args
            if tok == "Opt_err":
                sentinel += 1
                continue
            if tok not in enum_members:
                raise Fail("mount_opts token %s (line %d) not in Opt_ enum" % (tok, ln))
            used.add(tok)
            fl = norm(flag)
            if fl.startswith("(") and fl.endswith(")"):
                fl = norm(fl[1:-1])
            mf = "|".join(re.findall(r"\bMOPT_\w+", mflags)) or "0"
            R.add(tok, "mount_opts", "flag=%s;mopt=%s" % (fl, mf), ref(ln), "parsed",
                  with_cond("", cmap[ln]))
            n += 1
        if n + sentinel != count_text or sentinel != 1:
            raise Fail("self-check: %d '{Opt_' line starts vs %d rows + %d Opt_err sentinels" % (count_text, n, sentinel))
        report.append("self-check mount_opts: %d line-start entries == %d rows + 1 Opt_err sentinel" % (count_text, n))

        unused = sorted(((ln, k) for k, ln in enum_members.items() if k not in used))
        for ln, k in unused:
            report.append("UNUSED Opt_ enum member (not in param table, constant tables or ext4_mount_opts): %s linux:%s:%d" % (k, P_SUPER, ln))
        report.append("Opt_ enum members: %d, used: %d, unused: %d" % (len(enum_members), len(used), len(unused)))

    # ext4.h defines
    h = src.read(P_EXT4H)
    hm = mask(h)
    hc = cond_map(hm)
    hr = lambda ln: "linux:%s:%d" % (P_EXT4H, ln)
    defs = {}
    plain = {"mount": 0, "defm": 0}
    for ln, line in enumerate(hm.split("\n"), 1):
        m = re.match(r"#\s*define\s+(EXT4_MOUNT2?_\w+)\s+(\S+)", line)
        if m:
            plain["mount"] += 1
            R.add(m.group(1), "mount-flag", m.group(2), hr(ln), "text-only",
                  with_cond("EXT4_MOUNT2_* is s_mount_opt2" if "MOUNT2" in m.group(1) else "", hc[ln]))
            defs.setdefault(m.group(1), []).append(m.group(2))
        m = re.match(r"#\s*define\s+(EXT4_DEFM_\w+)\s+(\S+)", line)
        if m:
            plain["defm"] += 1
            R.add(m.group(1), "defm", m.group(2), hr(ln), "text-only", "s_default_mount_opts bit")
            defs.setdefault(m.group(1), []).append(m.group(2))
    raw_mount = len(re.findall(r"(?m)^#\s*define\s+EXT4_MOUNT2?_\w+", h))
    raw_defm = len(re.findall(r"(?m)^#\s*define\s+EXT4_DEFM_\w+", h))
    if raw_mount != plain["mount"] or raw_defm != plain["defm"]:
        raise Fail("self-check: raw define counts %d/%d vs rows %d/%d" % (raw_mount, raw_defm, plain["mount"], plain["defm"]))
    if plain["mount"] == 0 or plain["defm"] == 0:
        raise Fail("no EXT4_MOUNT/EXT4_DEFM defines found in %s" % P_EXT4H)
    report.append("self-check defines: EXT4_MOUNT*/%d and EXT4_DEFM/%d counted by a raw line regex == rows" % (plain["mount"], plain["defm"]))

    # data flags
    if "EXT4_MOUNT_DATA_FLAGS" not in defs:
        raise Fail("EXT4_MOUNT_DATA_FLAGS not found")
    mval = int(defs["EXT4_MOUNT_DATA_FLAGS"][0], 0)
    for mem in ("EXT4_MOUNT_JOURNAL_DATA", "EXT4_MOUNT_ORDERED_DATA", "EXT4_MOUNT_WRITEBACK_DATA"):
        if mem not in defs:
            raise Fail("%s not found" % mem)
        v = int(defs[mem][0], 0)
        if v & ~mval:
            raise Fail("%s=%#x outside EXT4_MOUNT_DATA_FLAGS=%#x" % (mem, v, mval))
        ln = [r for r in R.rows if r[0] == mem and r[1] == "mount-flag"][0][3]
        R.add(mem, "data-flags", defs[mem][0], ln, "text-only",
              "member of EXT4_MOUNT_DATA_FLAGS (mask %s); selected by data=%s" %
              (defs["EXT4_MOUNT_DATA_FLAGS"][0], mem.split("_")[2].lower().replace("data", "journal") if False else
               {"JOURNAL": "journal", "ORDERED": "ordered", "WRITEBACK": "writeback"}[mem.split("_")[2]]))
    report.append("data-flags: 3 members within mask %#x" % mval)

    # s_mount_opts
    names = [f for f in src.listdir("fs/ext4") if f.endswith((".c", ".h"))]
    n_smo = 0
    pat = re.compile(r"(?:->|\.)s_mount_opts\b|\bs_mount_opts\s*\[\s*\d+\s*\]\s*;")
    for f in names:
        t0 = time.time()
        txt = raw if f == "super.c" else (h if f == "ext4.h" else src.read("fs/ext4/" + f))
        if "s_mount_opts" not in txt:
            continue
        mt = mask(txt)
        lines = mt.split("\n")
        for ln, line in enumerate(lines, 1):
            if not pat.search(line):
                continue
            fn = ""
            if f.endswith(".c"):
                for k in range(ln - 1, 0, -1):
                    mm = re.match(r"^(?:static\s+)?(?:[\w\s\*]*?[\s\*])?(\w+)\s*\(", lines[k - 1])
                    if mm and not lines[k - 1].rstrip().endswith(";") and not lines[k - 1].startswith(("#", "}", "{", "\t", " ")):
                        fn = mm.group(1)
                        break
                if not fn:
                    raise Fail("no enclosing function for s_mount_opts at %s:%d" % (f, ln))
            item = "s_mount_opts@%s" % (fn if fn else "struct ext4_super_block")
            R.add(item, "s_mount_opts", norm(line), "linux:fs/ext4/%s:%d" % (f, ln), "text-only",
                  "field definition" if not fn else "use in function %s" % fn)
            n_smo += 1
        if time.time() - t0 > FILE_LIMIT:
            raise Fail("file limit exceeded for %s" % f)
    if n_smo < 1:
        # the superblock mount-option string field did not exist yet in the kernel at this tag
        print("SKIP: no s_mount_opts field or use in fs/ext4 at %s: group s_mount_opts not written" % src.tag,
              file=sys.stderr)
        report.append("s_mount_opts: absent at this tag, group not written")
        return form
    if n_smo < 2:
        print("SKIP: s_mount_opts has only its field definition in fs/ext4 at %s (no use yet)" % src.tag, file=sys.stderr)
    # the parse call
    pm = re.search(r"(?m)^(?:static\s+)?int\s+(\w*sb_mount_options\w*)\s*\(", masked)
    parse_site = None
    if pm:
        fe = match_close(masked, masked.index("{", pm.end()), "{", "}")
        body_ = masked[pm.start():fe]
        cm = re.search(r"\bparse_options\s*\(", body_)
        if not cm:
            raise Fail("function %s has no parse_options call" % pm.group(1))
        ln = lineno(masked, pm.start() + cm.start())
        R.add("parse_options@%s" % pm.group(1), "s_mount_opts", norm(masked.split("\n")[ln - 1]),
              ref(ln), "text-only", "superblock option string is parsed by the same parse_options as the mount string")
        parse_site = ln
    else:
        # older tags: parse in the fill_super path
        cm = re.search(r"s_mount_opts\[0\]", masked)
        if cm:
            i = cm.start()
            j = masked.find("parse_options(", i)
            if j < 0 or j - i > 1500:
                raise Fail("no parse_options call after the s_mount_opts test")
        else:
            # older form (v3.1 to v3.x): parse_options((char *) sbi->s_es->s_mount_opts, ...) with no [0] test
            cm = re.search(r"\bparse_options\s*\(\s*\(char\s*\*\)\s*\w+->s_es->s_mount_opts\b", masked)
            j = cm.start() if cm else -1
        if j < 0:
            print("SKIP: the superblock s_mount_opts string is not parsed in %s at %s (no parse call found): "
                  "parse_options@s_mount_opts row not written" % (P_SUPER, src.tag), file=sys.stderr)
        else:
            parse_site = lineno(masked, j)
            R.add("parse_options@s_mount_opts", "s_mount_opts", norm(masked.split("\n")[parse_site - 1]),
                  ref(parse_site), "text-only", "superblock option string parse call")
    report.append("s_mount_opts: %d uses in fs/ext4, parse call at line %s" % (n_smo, parse_site))
    return form


# ---------------------------------------------------------------- e2fsprogs
def e2fs_rows(src, R, report, linux_defm, strict=True):
    P_FS, P_MNT = "lib/ext2fs/ext2_fs.h", "lib/e2p/mntopts.c"
    fs = mask(src.read(P_FS))
    fsc = cond_map(fs)
    vals = {}
    n = 0
    for ln, line in enumerate(fs.split("\n"), 1):
        m = re.match(r"#\s*define\s+(EXT[234]_DEFM_\w+)\s+(\S+)", line)
        if m:
            R.add(m.group(1), "defm", m.group(2), "e2fsprogs:%s:%d" % (P_FS, ln), "text-only",
                  "s_default_mount_opts bit")
            vals[m.group(1)] = (m.group(2), ln)
            n += 1
    raw_n = len(re.findall(r"(?m)^#\s*define\s+EXT[234]_DEFM_\w+", fs))
    if n == 0 or raw_n != n:
        raise Fail("self-check: e2fsprogs DEFM defines %d vs raw %d" % (n, raw_n))
    # cross-check kernel vs e2fsprogs by suffix
    ksuf = {k.split("DEFM_", 1)[1]: v for k, v in linux_defm.items()}
    esuf = {k.split("DEFM_", 1)[1]: v[0] for k, v in vals.items()}
    # With the current default tags for both sides, a name on one side only is a failure. When a tag is set to
    # another release the two sides come from different releases, so a name on one side only is a note on stderr;
    # values of names on both sides must still be equal.
    def one_sided(msg):
        if strict:
            raise Fail(msg)
        print("NOTE: %s (tags differ in release, not a failure)" % msg, file=sys.stderr)
    for s, v in ksuf.items():
        if s not in esuf:
            one_sided("DEFM_%s is in the kernel but not in e2fsprogs" % s)
            continue
        if int(esuf[s], 0) != int(v, 0):
            raise Fail("DEFM_%s differs: kernel %s, e2fsprogs %s" % (s, v, esuf[s]))
    for s in esuf:
        if s not in ksuf:
            one_sided("DEFM_%s is in e2fsprogs but not in the kernel" % s)
    report.append("self-check defm: %d kernel names == %d e2fsprogs names (by suffix), values equal" % (len(ksuf), len(esuf)))

    raw = src.read(P_MNT)
    m = mask(raw)
    withstr = keep_strings(m, raw)
    tb = table_region(m, r"\bmntopt_list\s*\[\s*\]\s*=\s*\{", "mntopt_list")
    if not tb:
        raise Fail("mntopt_list[] not found in %s" % P_MNT)
    b, e = tb
    body = withstr[b + 1:e]
    count_text = len(re.findall(r"(?m)^[ \t]*\{\s*\w+\s*,\s*\"", body))
    k = 0
    for mm in re.finditer(r"\{\s*(\w+)\s*,\s*(\"[^\"]*\"|0)\s*\}", body):
        if mm.group(2) == "0":
            continue
        macro = mm.group(1)
        if macro not in vals:
            raise Fail("mask %s in mntopt_list is not a DEFM define in %s" % (macro, P_FS))
        ln = lineno(withstr, b + 1 + mm.start())
        R.add(mm.group(2).strip('"'), "e2p-mntopt", vals[macro][0],
              "e2fsprogs:%s:%d" % (P_MNT, ln), "parsed", "mask %s (%s:%d)" % (macro, P_FS, vals[macro][1]))
        k += 1
    if k != count_text or k == 0:
        raise Fail("self-check: %d mntopt_list line starts vs %d rows" % (count_text, k))
    report.append("self-check e2p-mntopt: %d == %d" % (count_text, k))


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



def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--src-root", default=os.environ.get("CORPUS_SRC") or os.path.join(os.path.expanduser("~"), ".cache", "corpus-src"))
    ap.add_argument("--linux-tag", default="v7.3")
    ap.add_argument("--e2fsprogs-tag", default="v1.47.4")
    ap.add_argument("--at-tag", default=None,
                    help="run at this tag: TAG (a v1.* tag is e2fsprogs, any other linux) or linux=TAG,e2fsprogs=TAG; "
                         "overrides --linux-tag / --e2fsprogs-tag")
    ap.add_argument("--out", default=".corpus-work/ext4/lists/recipe/mount-options.tsv")
    a = ap.parse_args()
    if a.at_tag:
        try:
            a.linux_tag, a.e2fsprogs_tag = resolve_at_tag(a.at_tag, a.linux_tag, a.e2fsprogs_tag)
        except ValueError as ex:
            sys.stderr.write("FAIL: %s\n" % ex)
            return 1
    wd = watchdog(TOTAL_LIMIT, "total run")
    R = Rows()
    report = []
    absent = []
    try:
        lin = Source(a.src_root, "linux", a.linux_tag)
        e2 = Source(a.src_root, "e2fsprogs", a.e2fsprogs_tag)
        try:
            form = linux_rows(lin, R, report)
            report.insert(0, "linux form: %s" % form)
        except Absent as ex:
            sys.stderr.write("NOTE: %s: one not-present row\n" % ex)
            absent.append(absent_row("%s:%s" % (ex.source, ex.path), ex.tag, ex.since))
        linux_defm = {r[0]: r[2] for r in R.rows if r[1] == "defm"}
        strict = (a.linux_tag == ap.get_default("linux_tag") and a.e2fsprogs_tag == ap.get_default("e2fsprogs_tag"))
        try:
            e2fs_rows(e2, R, report, linux_defm, strict)
        except Absent as ex:
            sys.stderr.write("NOTE: %s: one not-present row\n" % ex)
            absent.append(absent_row("%s:%s" % (ex.source, ex.path), ex.tag, ex.since))
    except Fail as ex:
        sys.stderr.write("FAIL: %s\n" % ex)
        return 2
    finally:
        wd.cancel()
    # The vocabulary rows get the shape a case record spells: {"mount": "data=journal"} -> mount|data|journal; a flag or
    # value option {"mount": "commit=30"} -> the row mount|commit|<kind>. Every other row keeps its symbol as item.
    out = []
    for item, group, value, ref, how, notes in R.rows:
        if group == "fs_param":
            kind, _, sym = value.partition(":")
            out.append(("mount", item, kind, ref, how, ("kernel symbol %s" % sym) + ("; " + notes if notes else "")))
        elif group == "fs_param_enum":
            name, _, val = item.partition("=")
            out.append(("mount", name, val, ref, how, ("constant %s" % value) + ("; " + notes if notes else "")))
        else:
            out.append((item, group, value, ref, how, notes))
    out.extend(absent)
    try:
        n_rows, dups = write_recipe_tsv(a.out, out)
    except ValueError as ex:
        sys.stderr.write("FAIL: %s\n" % ex)
        return 4
    report_dups(dups)
    rows = sorted(out, key=lambda r: (r[1], r[0], r[3]))
    for l in report:
        print(l)
    from collections import Counter
    g, h = Counter(r[1] for r in R.rows), Counter(r[4] for r in rows)  # groups as extracted (before the vocabulary reshape)
    print("rows: %d (%d before merging %d duplicate keys)" % (n_rows, len(rows), len(dups)))
    for k in sorted(g):
        print("group %s: %d" % (k, g[k]))
    for k in sorted(h):
        print("how %s: %d" % (k, h[k]))
    print("SELF-CHECK PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
