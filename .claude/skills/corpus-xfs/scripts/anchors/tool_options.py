#!/usr/bin/env python3
"""tool_options.py - anchor list "tool-options" (recipe) for the XFS corpus.

Run:    python tool_options.py --out .corpus-work/xfs/lists/recipe/tool-options.tsv \
            [--src-root DIR] [--xfsprogs-tag v7.3.0] [--at-tag xfsprogs-dev=Release-1_0_0] [--man-diff FILE]
Needs:  Python 3.8+, stdlib only; git on PATH when the tree <src-root>/xfsprogs-dev/<tag> is
        not a directory (then `git show <tag>:<path>` runs in the checkout found under
        <src-root>/xfsprogs-dev/*/.git). --src-root defaults to $CORPUS_SRC, else ~/.cache/corpus-src.

Rows (item = tool, group, value):
  mkfs.xfs        group = option letter (value empty; notes say whether it takes an argument);
                  group = letter + value = suboption for every entry of the opt_params subopts
                  tables (-b -c -d -i -l -m -n -p -r -s); long option --unsupported.
  mkfs.xfs:config group = ini section (opt_params .ini_section), value = key (the suboption).
                  (mkfs/config.c does not exist in v7.3.0; config keys are the ini_section and
                  suboption names of xfs_mkfs.c, which the lts_*.conf files use.)
  xfs_db, xfs_io, xfs_quota, xfs_spaceman
                  group = command name, value empty = the command (alias, args, one-liner in notes);
                  value "-x" = a flag of that command (how getopt = from the getopt string in the
                  command's function; how table = only in the args usage string);
                  group "-x" (empty value) = a program option of the tool itself (getopt).
  xfs_admin (getopts in db/xfs_admin.sh), xfs_repair (+ -o and -c suboptions), xfs_growfs,
  xfs_logprint, xfs_mdrestore, xfs_copy, xfs_fsr, xfs_scrub, xfs_estimate: group = -letter.
`how`: table (cmdinfo_t tables, subopt arrays), getopt (getopt strings), define (#define string).
Self-checks (all must agree, else exit 1): (1) registered commands found == add_command(&x) calls
per tool; (2) subopt strings == enum members per mkfs/repair table; (3) getopt letters == letters
of a plain-text scan of every getopt string literal. Man-page cross-check (informational):
letters of man pages vs code, printed as MAN lines and written to --man-diff.
Old tags: a file missing at a tag other than the pinned one gives one not-present row (how absent).
Exit 0 on success; 1 on a missing file at the pinned tag, parse failure, unresolved name or
self-check mismatch. Nothing is written in place of an error.
"""
import argparse, os, re, subprocess, sys, time

TOTAL_S = 600
T0 = time.time()
PINNED = "v7.3.0"


def die(msg):
    print("ERROR: " + msg, file=sys.stderr)
    sys.exit(1)


class Src:
    def __init__(self, root, tag):
        self.tag = tag
        self.base = os.path.join(root, "xfsprogs-dev")
        self.dir = os.path.join(self.base, tag)
        self.git = None
        if not os.path.isdir(self.dir):
            for d in sorted(os.listdir(self.base)) if os.path.isdir(self.base) else []:
                if os.path.isdir(os.path.join(self.base, d, ".git")):
                    self.git = os.path.join(self.base, d)
                    break
            if not self.git:
                die("no tree or checkout for xfsprogs-dev " + tag)
        elif os.path.isdir(os.path.join(self.dir, ".git")):
            pass
        self.reads = []

    def read(self, rel):
        if self.git is None:
            p = os.path.join(self.dir, rel)
            if not os.path.isfile(p):
                return None
            self.reads.append(rel)
            return open(p, encoding="utf-8", errors="replace").read()
        r = subprocess.run(["git", "-C", self.git, "show", "%s:%s" % (self.tag, rel)], capture_output=True)
        if r.returncode:
            return None
        self.reads.append(rel)
        return r.stdout.decode("utf-8", "replace")

    def listdir(self, rel):
        if self.git is None:
            p = os.path.join(self.dir, rel)
            return sorted(os.listdir(p)) if os.path.isdir(p) else []
        r = subprocess.run(["git", "-C", self.git, "ls-tree", "--name-only", self.tag, rel + "/"], capture_output=True)
        return sorted(os.path.basename(x) for x in r.stdout.decode().split()) if not r.returncode else []


def strip_comments(t):
    out = []
    i = 0
    n = len(t)
    while i < n:
        c = t[i]
        if c in "\"'":
            j = i + 1
            while j < n and t[j] != c:
                if t[j] == "\\":
                    j += 1
                if j < n and t[j] == "\n":
                    break
                j += 1
            out.append(t[i:j + 1])
            i = j + 1
        elif t.startswith("/*", i):
            j = t.find("*/", i + 2)
            j = n if j < 0 else j + 2
            out.append("".join(ch if ch == "\n" else " " for ch in t[i:j]))
            i = j
        elif t.startswith("//", i):
            j = t.find("\n", i)
            j = n if j < 0 else j
            out.append(" " * (j - i))
            i = j
        else:
            out.append(c)
            i += 1
    return "".join(out)


def mask(t):
    return re.sub(r'"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])*\'',
                  lambda m: m.group(0)[0] + "x" * (len(m.group(0)) - 2) + m.group(0)[-1], t)


def match_close(m, i, o="{", c="}"):
    d = 0
    for j in range(i, len(m)):
        if m[j] == o:
            d += 1
        elif m[j] == c:
            d -= 1
            if d == 0:
                return j
    die("unbalanced braces")


def split_top(m, t, a, b):
    parts = []
    d = 0
    s = a
    for j in range(a, b):
        ch = m[j]
        if ch in "({[":
            d += 1
        elif ch in ")}]":
            d -= 1
        elif ch == "," and d == 0:
            parts.append(t[s:j].strip())
            s = j + 1
    tail = t[s:b].strip()
    if tail:
        parts.append(tail)
    return parts


def lits(s):
    ps = re.findall(r'"((?:\\.|[^"\\])*)"', s)
    if not ps:
        return None
    return "".join(ps).replace('\\"', '"').replace("\\n", " ").replace("\\t", " ")


def lineno(t, off):
    return t.count("\n", 0, off) + 1


class Rows:
    def __init__(self):
        self.d = {}
        self.order = []

    def add(self, item, group, value, ref, how, notes=""):
        k = "%s|%s|%s" % (item, group, value)
        if k in self.d:
            r = self.d[k]
            if how == "getopt" and r[5] != "getopt":
                r[5] = "getopt"
            if ref and ref not in r[4]:
                r[6] = (r[6] + "; also " + ref).strip("; ")
            if notes and notes not in r[6]:
                r[6] = (r[6] + "; " + notes).strip("; ")
            print("DUPLICATE KEY merged: " + k, file=sys.stderr)
            return
        self.d[k] = [item, group, value, k, ref, how, notes]
        self.order.append(k)

    def write(self, path):
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write("item\tgroup\tvalue\tkey\tref\thow\tnotes\n")
            for k in sorted(self.order):
                f.write("\t".join(x.replace("\t", " ").replace("\n", " ") for x in self.d[k]) + "\n")


GETOPT_RE = re.compile(r'\bgetopt(?:_long)?\s*\(\s*argc\s*,\s*argv\s*,\s*(?P<s>"(?:\\.|[^"\\])*"|[A-Z_]+)')


def getopt_letters(spec):
    spec = spec.lstrip("+-:")
    out = []
    i = 0
    while i < len(spec):
        c = spec[i]
        i += 1
        if not c.isalnum():
            continue
        arg = False
        if i < len(spec) and spec[i] == ":":
            arg = True
            i += 1
            if i < len(spec) and spec[i] == ":":
                i += 1
        out.append((c, arg))
    return out


def find_getopt_specs(ct, defs):
    res = []
    for m in GETOPT_RE.finditer(ct):
        s = m.group("s")
        if s.startswith('"'):
            spec = s[1:-1]
        elif s in defs:
            spec = defs[s]
        else:
            die("unresolved getopt string %s at line %d" % (s, lineno(ct, m.start())))
        res.append((spec, m.start()))
    return res


def defines(ct):
    d = {}
    for m in re.finditer(r'^[ \t]*#[ \t]*define[ \t]+(\w+)[ \t]+\(?[ \t]*"((?:\\.|[^"\\])*)"', ct, re.M):
        d[m.group(1)] = m.group(2)
    return d


PROGRAMS = [
    ("xfs_repair", "repair/xfs_repair.c"), ("xfs_growfs", "growfs/xfs_growfs.c"),
    ("xfs_logprint", "logprint/logprint.c"), ("xfs_mdrestore", "mdrestore/xfs_mdrestore.c"),
    ("xfs_copy", "copy/xfs_copy.c"), ("xfs_fsr", "fsr/xfs_fsr.c"),
    ("xfs_db", "db/init.c"), ("xfs_io", "io/init.c"), ("xfs_quota", "quota/init.c"),
    ("xfs_spaceman", "spaceman/init.c"), ("xfs_scrub", "scrub/xfs_scrub.c"),
    ("xfs_estimate", "estimate/xfs_estimate.c"),
]
CMD_TOOLS = [("xfs_db", "db"), ("xfs_io", "io"), ("xfs_quota", "quota"), ("xfs_spaceman", "spaceman")]
MANS = {"mkfs.xfs": "man/man8/mkfs.xfs.8.in", "xfs_admin": "man/man8/xfs_admin.8",
        "xfs_copy": "man/man8/xfs_copy.8", "xfs_fsr": "man/man8/xfs_fsr.8",
        "xfs_growfs": "man/man8/xfs_growfs.8", "xfs_logprint": "man/man8/xfs_logprint.8",
        "xfs_mdrestore": "man/man8/xfs_mdrestore.8", "xfs_repair": "man/man8/xfs_repair.8",
        "xfs_db": "man/man8/xfs_db.8", "xfs_io": "man/man8/xfs_io.8",
        "xfs_quota": "man/man8/xfs_quota.8", "xfs_spaceman": "man/man8/xfs_spaceman.8",
        "xfs_scrub": "man/man8/xfs_scrub.8", "xfs_estimate": "man/man8/xfs_estimate.8"}


def absent(rows, item, path, tag):
    rows.add(item, "", "", "", "absent", "not present at %s: %s" % (tag, path))


def do_mkfs(S, rows, checks):
    path = "mkfs/xfs_mkfs.c"
    t = S.read(path)
    if t is None:
        if S.tag == PINNED:
            die("missing " + path)
        absent(rows, "mkfs.xfs", path, S.tag)
        return
    ct = strip_comments(t)
    mt = mask(ct)

    def ref(off):
        return "xfsprogs-dev:%s:%d" % (path, lineno(ct, off))
    d = defines(ct)
    spec = d.get("MKFS_GETOPT_STRING")
    off = max(ct.find("MKFS_GETOPT_STRING"), 0)
    if spec is None:
        ms = find_getopt_specs(ct, d)
        spec = ms[0][0] if ms else None
        off = ms[0][1] if ms else 0
    if spec is None:
        die("no getopt string in " + path)
    for c, a in getopt_letters(spec):
        rows.add("mkfs.xfs", c, "", ref(off), "define", "option -%s takes %s" % (c, "an argument" if a else "no argument"))
    checks["getopt"].append(("mkfs.xfs", {c for c, _ in getopt_letters(spec)}, set(re.findall(r"[A-Za-z]", spec))))
    for m in re.finditer(r'\.name\s*=\s*"(\w+)"\s*,\s*\.has_arg', ct):
        rows.add("mkfs.xfs", "--" + m.group(1), "", ref(m.start()), "table", "long option")
    nsub = 0
    nenum = 0
    blocks = list(re.finditer(r'static\s+struct\s+opt_params\s+(\w+)\s*=\s*\{', mt))
    if blocks:
        for m in blocks:
            e = match_close(mt, m.end() - 1)
            body = ct[m.end():e]
            bm = mt[m.end():e]
            nm = re.search(r"\.name\s*=\s*'(\w)'", body)
            if not nm:
                die("opt_params %s without .name" % m.group(1))
            let = nm.group(1)
            sec = re.search(r'\.ini_section\s*=\s*"(\w+)"', body)
            sm = re.search(r"\.subopts\s*=\s*\{", bm)
            se = match_close(bm, sm.end() - 1)
            for k in re.finditer(r'\[(\w+)\]\s*=\s*"([\w-]+)"', body[sm.end():se]):
                nsub += 1
                o = m.end() + sm.end() + k.start()
                rows.add("mkfs.xfs", let, k.group(2), ref(o), "table", "subopt of -%s (%s)" % (let, k.group(1)))
                if sec:
                    rows.add("mkfs.xfs:config", sec.group(1), k.group(2), ref(o), "table",
                             "ini section [%s] key; same suboption as -%s %s" % (sec.group(1), let, k.group(2)))
        for m in re.finditer(r'enum\s*\{([^}]*)\}', mt):
            names = [x for x in re.findall(r'\b(\w+)\b', ct[m.start(1):m.end(1)]) if not x.isdigit()]
            if names and re.fullmatch(r"[A-Z]_MAX_OPTS", names[-1]):
                nenum += len(names) - 1
        checks["subopt"].append(("mkfs.xfs", nsub, nenum))
    else:
        found = 0
        for m in re.finditer(r'(?:static\s+)?char\s*\*\s*(\w)opts\s*\[\s*\]\s*=\s*\{', mt):
            e = match_close(mt, m.end() - 1)
            for k in re.finditer(r'"(\w+)"', ct[m.end():e]):
                rows.add("mkfs.xfs", m.group(1), k.group(1), ref(m.start()), "table", "subopt (old array form)")
                found += 1
        if not found:
            if S.tag == PINNED:
                die("no subopt tables in " + path)
            absent(rows, "mkfs.xfs", "subopt tables in " + path, S.tag)


def do_repair_subopts(S, rows, checks):
    path = "repair/xfs_repair.c"
    t = S.read(path)
    if t is None:
        return
    ct = strip_comments(t)
    mt = mask(ct)
    n = 0
    ne = 0
    for let, arr, en in (("o", "o_opts", "o_opt_nums"), ("c", "c_opts", "c_opt_nums")):
        m = re.search(r'\bchar\s*\*\s*%s\s*\[\s*\]\s*=\s*\{' % arr, mt)
        if not m:
            if S.tag == PINNED:
                die("no %s in %s" % (arr, path))
            continue
        e = match_close(mt, m.end() - 1)
        for k in re.finditer(r'\[(\w+)\]\s*=\s*"(\w+)"', ct[m.end():e]):
            n += 1
            rows.add("xfs_repair", let, k.group(2), "xfsprogs-dev:%s:%d" % (path, lineno(ct, m.end() + k.start())),
                     "table", "-%s suboption (%s)" % (let, k.group(1)))
        em = re.search(r'enum\s+%s\s*\{([^}]*)\}' % en, mt)
        if em:
            ne += len(re.findall(r'\b([A-Z]\w*)\b', ct[em.start(1):em.end(1)])) - 1
    checks["subopt"].append(("xfs_repair", n, ne))


def do_programs(S, rows, checks):
    for tool, path in PROGRAMS:
        t = S.read(path)
        if t is None:
            if S.tag == PINNED:
                die("missing " + path)
            absent(rows, tool, path, S.tag)
            continue
        ct = strip_comments(t)
        d = defines(ct)
        specs = find_getopt_specs(ct, d)
        if not specs:
            if S.tag == PINNED:
                die("no getopt in " + path)
            absent(rows, tool, "getopt in " + path, S.tag)
            continue
        got = set()
        for spec, off in specs:
            for c, a in getopt_letters(spec):
                got.add(c)
                rows.add(tool, "-" + c, "", "xfsprogs-dev:%s:%d" % (path, lineno(ct, off)), "getopt",
                         "program option -%s takes %s" % (c, "an argument" if a else "no argument"))
        plain = set()
        for m in re.finditer(r'getopt(?:_long)?\s*\([^;]*?"((?:\\.|[^"\\])*)"', ct, re.S):
            plain |= set(re.findall(r"[A-Za-z]", m.group(1)))
        checks["getopt"].append((tool, got, plain))
    path = "db/xfs_admin.sh"
    t = S.read(path)
    if t is None:
        if S.tag == PINNED:
            die("missing " + path)
        absent(rows, "xfs_admin", path, S.tag)
        return
    m = re.search(r'getopts\s+"([^"]+)"', t)
    if not m:
        if S.tag == PINNED:
            die("no getopts in " + path)
        absent(rows, "xfs_admin", "getopts in " + path, S.tag)
        return
    ln = lineno(t, m.start())
    got = set()
    for c, a in getopt_letters(m.group(1)):
        got.add(c)
        rows.add("xfs_admin", "-" + c, "", "xfsprogs-dev:%s:%d" % (path, ln), "getopt",
                 "program option -%s takes %s" % (c, "an argument" if a else "no argument"))
    checks["getopt"].append(("xfs_admin", got, set(re.findall(r"[A-Za-z]", m.group(1)))))


CMD_FIELDS = ["name", "altname", "cfunc", "argmin", "argmax", "flags", "args", "oneline", "help"]


def do_commands(S, rows, checks, warns):
    for tool, d in CMD_TOOLS:
        files = [f for f in S.listdir(d) if f.endswith(".c")]
        if not files:
            if S.tag == PINNED:
                die("no files in " + d)
            absent(rows, tool, d + "/", S.tag)
            continue
        found = {}
        regs = 0
        registered = set()
        texts = {}
        for f in files:
            path = d + "/" + f
            t = S.read(path)
            if t is None:
                die("cannot read " + path)
            ct = strip_comments(t)
            mt = mask(ct)
            texts[f] = (ct, mt)
            for m in re.finditer(r'\badd_command\s*\(\s*&\s*(\w+)\s*\)', ct):
                regs += 1
                registered.add((f, m.group(1)))
            for m in re.finditer(r'\b(?:cmdinfo_t|struct\s+cmdinfo)\s+(\w+)\s*=\s*\{', mt):
                e = match_close(mt, m.end() - 1)
                rec = {"_off": m.start()}
                for i, p in enumerate(split_top(mt, ct, m.end(), e)):
                    dm = re.match(r'\.(\w+)\s*=\s*(.*)$', p, re.S)
                    if dm:
                        rec[dm.group(1)] = dm.group(2).strip()
                    elif i < len(CMD_FIELDS):
                        rec[CMD_FIELDS[i]] = p
                found[(f, m.group(1))] = rec
            declared = set(re.findall(r'\b(?:cmdinfo_t|struct\s+cmdinfo)\s+(\w+)\s*(?:;|=)', mt))
            for m in re.finditer(r'\b(\w+)\.(name|altname|cfunc|argmin|argmax|flags|args|oneline|help)\s*=\s*([^;]*);', mt):
                if m.group(1) not in declared:
                    continue
                rec = found.setdefault((f, m.group(1)), {"_off": m.start()})
                rec[m.group(2)] = ct[m.start(3):m.end(3)].strip()
        count = 0
        for key, rec in sorted(found.items()):
            f, var = key
            if "name" not in rec:
                continue
            ct, mt = texts[f]
            name = lits(rec["name"])
            if name is None:
                if rec["name"] == "NULL":
                    continue
                die("unresolved command name %r in %s/%s" % (rec["name"], d, f))
            ref = "xfsprogs-dev:%s/%s:%d" % (d, f, lineno(ct, rec["_off"]))
            alt = lits(rec["altname"]) if rec.get("altname", "NULL") != "NULL" else None
            args = lits(rec.get("args", "")) or ""
            one = lits(rec.get("oneline", "")) or ""
            notes = []
            if alt:
                notes.append("alias " + alt)
            if args:
                notes.append("args: " + args)
            if one:
                notes.append(one)
            if key not in registered:
                notes.append("defined but no add_command(&%s) in this file" % var)
            else:
                count += 1
            rows.add(tool, name, "", ref, "table", "; ".join(notes))
            if alt:
                rows.add(tool, alt, "", ref, "table", "alias of " + name)
            letters = {}
            for m in re.finditer(r'(?<![\w-])-([A-Za-z])\b', args):
                letters.setdefault(m.group(1), ("table", "usage string only"))
            cf = rec.get("cfunc", "")
            if re.fullmatch(r"\w+", cf or ""):
                fm = re.search(r'(?<![\w.>])%s\s*\(\s*(?:int|struct\s+\w+\s*\*?)[^;{)]*\)\s*\{' % re.escape(cf), mt)
                if fm:
                    e = match_close(mt, fm.end() - 1)
                    body = ct[fm.end():e]
                    for spec, off in find_getopt_specs(body, defines(ct)):
                        for c, a in getopt_letters(spec):
                            letters[c] = ("getopt", "getopt in %s takes %s" % (cf, "an argument" if a else "no argument"))
                else:
                    warns.append("%s %s: function %s body not found in %s (flags from usage string only)" % (tool, name, cf, f))
            for c, (how, n) in sorted(letters.items()):
                rows.add(tool, name, "-" + c, ref, how, n)
        checks["cmds"].append((tool, count, regs))


def man_check(S, rows, out_diff):
    lines = []
    for tool, path in MANS.items():
        t = S.read(path)
        if t is None:
            lines.append("%s: man page %s not present" % (tool, path))
            continue
        man = set(re.findall(r'\\fB\\?-([A-Za-z])\b', t)) | set(re.findall(r'^\.BR?\s+\\?-([A-Za-z])\b', t, re.M))
        code = set()
        for r in rows.d.values():
            if r[0] == tool and r[2] == "":
                if re.fullmatch(r"-[A-Za-z]", r[1]):
                    code.add(r[1][1])
                elif tool == "mkfs.xfs" and re.fullmatch(r"[A-Za-z]", r[1]):
                    code.add(r[1])
        lines.append("%s: in code not man: %s | in man not code: %s" % (
            tool, "".join(sorted(code - man)) or "-", "".join(sorted(man - code)) or "-"))
    if out_diff:
        open(out_diff, "w", encoding="utf-8").write("\n".join(lines) + "\n")
    return lines


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src-root", default=os.environ.get("CORPUS_SRC") or os.path.expanduser("~/.cache/corpus-src"))
    ap.add_argument("--out", required=True)
    ap.add_argument("--xfsprogs-tag", default=PINNED)
    ap.add_argument("--at-tag", default=None)
    ap.add_argument("--man-diff", default=None)
    a = ap.parse_args()
    tag = a.xfsprogs_tag
    if a.at_tag:
        for kv in a.at_tag.split(","):
            k, sep, v = kv.partition("=")
            tag = v if sep else k
    S = Src(a.src_root, tag)
    rows = Rows()
    checks = {"getopt": [], "subopt": [], "cmds": []}
    warns = []
    do_mkfs(S, rows, checks)
    do_repair_subopts(S, rows, checks)
    do_programs(S, rows, checks)
    do_commands(S, rows, checks, warns)
    bad = []
    for tool, got, plain in checks["getopt"]:
        if got != plain:
            bad.append("getopt %s: %s vs %s" % (tool, sorted(got), sorted(plain)))
    for tool, n, ne in checks["subopt"]:
        if n != ne:
            bad.append("subopt %s: strings %d vs enum members %d" % (tool, n, ne))
    for tool, n, regs in checks["cmds"]:
        if n != regs:
            bad.append("commands %s: found registered %d vs add_command calls %d" % (tool, n, regs))
    if time.time() - T0 > TOTAL_S:
        bad.append("timeout")
    for w in warns:
        print("WARN " + w)
    for l in man_check(S, rows, a.man_diff):
        print("MAN " + l)
    if bad:
        for b in bad:
            print("SELFCHECK MISMATCH: " + b, file=sys.stderr)
        sys.exit(1)
    rows.write(a.out)
    per = {}
    for r in rows.d.values():
        per[r[0]] = per.get(r[0], 0) + 1
    print("tag %s rows %d: %s" % (tag, len(rows.d), ", ".join("%s=%d" % kv for kv in sorted(per.items()))))
    print("selfcheck ok: cmds %s; subopts %s; getopt tools %d" % (checks["cmds"], checks["subopt"], len(checks["getopt"])))
    print("files read: %d" % len(S.reads))


if __name__ == "__main__":
    main()
