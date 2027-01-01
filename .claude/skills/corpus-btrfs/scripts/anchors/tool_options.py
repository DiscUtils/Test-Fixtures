#!/usr/bin/env python3
"""tool_options.py - anchor list "tool-options" (recipe) for the Btrfs corpus.

Run:    python tool_options.py --out .corpus-work/btrfs/lists/recipe/tool-options.tsv \
            [--src-root DIR] [--at-tag btrfs-progs=v0.19] [--doc-diff FILE]
Needs:  Python 3.8+, stdlib; git on PATH. --src-root defaults to $CORPUS_SRC, else ~/.cache/corpus-src;
        the checkout is <src-root>/btrfs-progs/v7.3 (other tags: `git show` there, no lazy fetch).

Rows: item = tool or full command ("btrfs subvolume snapshot"), group = option ("-r", "--format"; empty =
the command itself), value = a named argument value (feature, profile, checksum, filter, field ...).
how: getopt (getopt string), table (long-option / feature / command table), define (string compare).
Self-checks (pinned tag; exit 1 on mismatch): getopt calls seen by a plain scan of the files == calls
attributed to a command; long-option entries by a plain scan == entries parsed; defined commands ==
commands written. The Documentation/*.rst comparison is informational (DOC lines, --doc-diff).
At other tags the commands tree is not rebuilt: every .c file with getopt is listed (item = file path).
"""
import argparse, os, re, subprocess, sys

PINNED = "v7.3"
ENV = dict(os.environ, GIT_NO_LAZY_FETCH="1")
TOOLS = {"mkfs/main.c": "mkfs.btrfs", "tune/main.c": "btrfstune", "convert/main.c": "btrfs-convert",
         "btrfs-corrupt-block.c": "btrfs-corrupt-block", "image/main.c": "btrfs-image",
         "btrfs-map-logical.c": "btrfs-map-logical", "btrfs-find-root.c": "btrfs-find-root",
         "btrfs-select-super.c": "btrfs-select-super"}


def die(msg):
    print("ERROR: " + msg, file=sys.stderr)
    sys.exit(1)


class Src:
    def __init__(self, root, tag):
        self.co = os.path.join(root, "btrfs-progs", PINNED)
        self.tag = tag
        if not os.path.isdir(self.co):
            die("no checkout " + self.co)

    def git(self, *a):
        r = subprocess.run(["git", "-C", self.co] + list(a), capture_output=True, env=ENV)
        return r.stdout.decode("utf-8", "replace") if not r.returncode else None

    def files(self):
        if self.tag == PINNED:
            out = []
            for d, sub, fs in os.walk(self.co):
                sub[:] = [s for s in sub if s != ".git"]
                out += [os.path.relpath(os.path.join(d, f), self.co).replace("\\", "/") for f in fs]
            return sorted(out)
        t = self.git("ls-tree", "-r", "--name-only", self.tag)
        if t is None:
            die("cannot list tag " + self.tag)
        return sorted(t.split("\n"))

    def read(self, rel):
        if self.tag == PINNED:
            p = os.path.join(self.co, rel)
            return open(p, encoding="utf-8", errors="replace").read() if os.path.isfile(p) else None
        return self.git("show", "%s:%s" % (self.tag, rel))


TOKEN = re.compile(r'//[^\n]*|/\*.*?\*/|"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])*\'', re.S)


def blank(s):
    return re.sub(r"[^\n]", " ", s)


class File:
    def __init__(self, path, text):
        self.path = path
        self.ct = TOKEN.sub(lambda m: blank(m.group()) if m.group()[0] == "/" else m.group(), text)
        m = TOKEN.sub(lambda x: blank(x.group()) if x.group()[0] == "/" else
                      x.group()[0] + "x" * (len(x.group()) - 2) + x.group()[-1], text)
        self.mt = re.sub(r"^[ \t]*#(?:[^\n]*\\\n)*[^\n]*", lambda x: blank(x.group()), m, flags=re.M)
        self.guard = []
        st = []
        for l in self.ct.split("\n"):
            d = re.match(r"\s*#\s*(ifdef|ifndef|if|else|elif|endif)\b\s*(.*)", l)
            if d:
                k, c = d.groups()
                if k.startswith("if"):
                    st.append(("!" if k == "ifndef" else "") + c.strip())
                elif k == "endif" and st:
                    st.pop()
                elif st:
                    st[-1] = "!" + st[-1]
            self.guard.append([g for g in st if re.search(r"EXPERIMENTAL|ZONED|COMPRESSION", g)])
        self.funcs = {}
        depth = 0
        for i, c in enumerate(self.mt):
            if c == "{":
                if depth == 0:
                    j = i - 1
                    while j > 0 and self.mt[j].isspace():
                        j -= 1
                    if self.mt[j] == ")":
                        d = 0
                        while j >= 0:
                            d += {")": 1, "(": -1}.get(self.mt[j], 0)
                            if d == 0:
                                break
                            j -= 1
                        n = re.search(r"(\w+)\s*$", self.mt[max(0, j - 200):j])
                        if n:
                            self.funcs[n.group(1)] = (i, self.close(i))
                depth += 1
            elif c == "}":
                depth -= 1

    def close(self, i):
        d = 0
        for j in range(i, len(self.mt)):
            d += {"{": 1, "}": -1}.get(self.mt[j], 0)
            if d == 0:
                return j
        die("unbalanced braces in " + self.path)

    def line(self, off):
        return self.ct.count("\n", 0, off) + 1

    def ref(self, off):
        return "btrfs-progs:%s:%d" % (self.path, self.line(off))

    def note(self, off):
        g = self.guard[self.line(off) - 1]
        if any(x == "EXPERIMENTAL" or x.startswith("EXPERIMENTAL") for x in g):
            return "EXPERIMENTAL build only"
        return "build guard: " + " && ".join(g) if g else ""


class Rows:
    def __init__(self):
        self.d = {}

    def add(self, item, group, value, ref, how, note=""):
        k = "%s|%s|%s" % (item, group, value)
        r = self.d.get(k)
        if r:
            if note and note not in r[6]:
                r[6] = (r[6] + "; " + note).strip("; ")
            return
        self.d[k] = [item, group, value, k, ref, how, note]

    def write(self, path):
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write("item\tgroup\tvalue\tkey\tref\thow\tnotes\n")
            for k in sorted(self.d):
                f.write("\t".join(re.sub(r"\s+", " ", x) for x in self.d[k]) + "\n")


GETOPT = re.compile(r"\bgetopt(?:_long)?\s*\(\s*\w+\s*,\s*\w+\s*,\s*")
STR = re.compile(r'(?:\s*"(?:\\.|[^"\\\n])*")+')
LONG = re.compile(r'\{\s*"([^"\n]*)"\s*,\s*(required_argument|no_argument|optional_argument|[012])\s*,'
                  r'\s*[^,{}]*,\s*([^{}]*?)\s*\}')
CMP = re.compile(r'\b(?:str(?:case)?cmp|strncmp|strncasecmp|string_has_prefix)\s*\(\s*([^,]*?)\s*,\s*"([^"\n]*)"')


def lit(s):
    return "".join(re.findall(r'"((?:\\.|[^"\\])*)"', s))


def letters(spec):
    return [(m.group(1), {"": "no argument", ":": "takes an argument", "::": "optional argument"}[m.group(2)])
            for m in re.finditer(r"([A-Za-z0-9])(:{0,2})", spec)]


class Ctx:
    def __init__(self, files):
        self.files = files
        self.global_funcs = {}
        for f in files.values():
            for n, span in f.funcs.items():
                self.global_funcs.setdefault(n, []).append((f, span))
        self.calls = set()
        self.longs = set()

    def lookup(self, f, name):
        if name in f.funcs:
            return f, f.funcs[name]
        c = self.global_funcs.get(name)
        return c[0] if c and len(c) == 1 else None

    def literals(self, f, name, seen):
        """string literals a parser function compares its input with (two levels)"""
        hit = self.lookup(f, name)
        if not hit or name in seen:
            return []
        seen.add(name)
        g, (a, b) = hit
        body = g.ct[a:b]
        out = [(m.group(2), g, a + m.start()) for m in CMP.finditer(body)]
        if len(seen) < 3:
            for m in re.finditer(r"\b(parse_\w+)\s*\(", body):
                out += self.literals(g, m.group(1), seen)
        return out


def scan_region(cx, rows, item, f, a, b):
    """options of the getopt calls in f.ct[a:b]"""
    body = f.ct[a:b]
    calls = list(GETOPT.finditer(body))
    short, longs = {}, []
    for m in calls:
        cx.calls.add((f.path, a + m.start()))
        s = STR.match(body, m.end())
        if not s:
            die("getopt string is not a literal at " + f.ref(a + m.start()))
        for c, arg in letters(lit(s.group())):
            short.setdefault(c, (arg, a + m.start()))
    for m in LONG.finditer(body):
        off = a + m.start()
        cx.longs.add((f.path, off))
        longs.append((m.group(1), m.group(2), m.group(3).strip(), off))
    opt_of = {}
    paired = {}
    for name, has, val, off in longs:
        arg = {"required_argument": "takes an argument", "1": "takes an argument", "optional_argument": "optional argument",
               "2": "optional argument"}.get(has, "no argument")
        c = re.fullmatch(r"'(\w)'", val)
        if c and c.group(1) in short:
            paired.setdefault(c.group(1), []).append("--" + name)
            opt_of.setdefault(val, "-" + c.group(1))
            continue
        note = arg
        if val in opt_of:
            note += "; same as " + opt_of[val]
        opt_of.setdefault(val, "--" + name)
        rows.add(item, "--" + name, "", f.ref(off), "table", "; ".join(x for x in (note, f.note(off)) if x))
    for c, (arg, off) in short.items():
        notes = [arg] + ["long " + x for x in paired.get(c, [])] + [f.note(off)]
        rows.add(item, "-" + c, "", f.ref(off), "getopt", "; ".join(x for x in notes if x))
        opt_of.setdefault("'%s'" % c, "-" + c)
    # values of option arguments, taken from the switch cases
    cases = list(re.finditer(r"\bcase\s+('\w'|\w+)\s*:", body))
    for i, m in enumerate(cases):
        opt = opt_of.get(m.group(1))
        if not opt:
            continue
        end = cases[i + 1].start() if i + 1 < len(cases) else len(body)
        br = body.find("break;", m.end(), end)
        blk = body[m.end():br if br > 0 else end]
        found = [(x.group(2), f, a + m.end() + x.start()) for x in CMP.finditer(blk) if "optarg" in x.group(1)]
        for x in re.finditer(r"\b(\w*parse\w*)\s*\(\s*optarg\b", blk):
            found += cx.literals(f, x.group(1), set())
        for v, g, off in found:
            if v:
                rows.add(item, opt, v.rstrip(":"), g.ref(off), "define", g.note(off) or f.note(a + m.start()))
    return len(calls)


def command_tree(files):
    cmds, groups = {}, {}
    for f in files.values():
        for m in re.finditer(r"^(?:static\s+)?DEFINE_(\w+)\(([^;]*?)\);", f.ct, re.M | re.S):
            kind, args = m.group(1), [x.strip() for x in m.group(2).split(",")]
            name = args[0]
            tok = lit(args[1]) if len(args) > 1 else name
            fn, grp, flags = "cmd_" + name, None, ""
            if kind == "COMMAND":
                fn, grp, flags = args[2], args[4].lstrip("&( ").rstrip(") "), args[5]
            elif kind == "COMMAND_WITH_FLAGS":
                flags = args[2]
            elif kind.startswith("GROUP_COMMAND"):
                fn, grp = None, name + "_cmd_group"
            elif kind != "SIMPLE_COMMAND":
                continue
            c = cmds.setdefault(name, {"token": tok, "fn": fn, "group": None, "flags": {}, "f": f, "off": m.start()})
            if grp and grp != "NULL":
                c["group"] = grp
            for fl in re.findall(r"CMD_\w+", flags):
                c["flags"].setdefault(fl, f.note(m.start()))
        for m in re.finditer(r"struct\s+cmd_group\s+(\w+)\s*=\s*\{", f.mt):
            e = f.close(m.end() - 1)
            groups[m.group(1)] = re.findall(r"&\s*cmd_struct_(\w+)", f.ct[m.end():e])
    parent = {}
    for name, c in cmds.items():
        for child in groups.get(c["group"], []):
            parent[child] = name
    for g, members in groups.items():
        for x in members:
            if x not in cmds:
                die("group %s lists undefined command %s" % (g, x))

    def path(n):
        return (path(parent[n]) if n in parent else "btrfs") + " " + cmds[n]["token"]
    return cmds, path


def closure(cx, f, fn, seen):
    """the function and the functions it calls in the same file (or the unit-mode parser)"""
    hit = cx.lookup(f, fn)
    if not hit or fn in seen:
        return
    seen[fn] = hit
    g, (a, b) = hit
    for m in re.finditer(r"\b(\w+)\s*\(", g.mt[a:b]):
        n = m.group(1)
        if (n in g.funcs and not n.startswith("cmd_")) or n == "get_unit_mode_from_arg":
            closure(cx, g, n, seen)


def do_commands(cx, rows, files):
    cmds, path = command_tree(files)
    done = 0
    for name, c in sorted(cmds.items()):
        item = path(name)
        f = c["f"]
        done += 1
        notes = ["command group" if c["fn"] is None else "function " + c["fn"]]
        if "CMD_ALIAS" in c["flags"]:
            notes.append("alias")
        if "CMD_HIDDEN" in c["flags"]:
            notes.append("hidden")
        rows.add(item, "", "", f.ref(c["off"]), "table", "; ".join(x for x in notes + [f.note(c["off"])] if x))
        if "CMD_FORMAT_JSON" in c["flags"]:
            rows.add(item, "--format", "json", f.ref(c["off"]), "define",
                     "; ".join(x for x in ("global option of btrfs", c["flags"]["CMD_FORMAT_JSON"]) if x))
        if "CMD_DRY_RUN" in c["flags"]:
            rows.add(item, "--dry-run", "", f.ref(c["off"]), "define", "global option of btrfs")
        if c["fn"] is None:
            continue
        seen = {}
        closure(cx, f, c["fn"], seen)
        if c["fn"] not in seen:
            die("no body for %s (%s)" % (c["fn"], f.path))
        for fn, (g, (a, b)) in seen.items():
            if fn == "get_unit_mode_from_arg":
                for m in re.finditer(r'strcmp\s*\(\s*argv\[\w+\]\s*,\s*"(-[^"]+)"', g.ct[a:b]):
                    if m.group(1) != "--":
                        rows.add(item, m.group(1), "", g.ref(a + m.start()), "define", "common unit option")
                continue
            scan_region(cx, rows, item, g, a, b)
            for m in re.finditer(r'strcmp\s*\(\s*argv\[[^\]]*\]\s*,\s*"([^"]+)"', g.ct[a:b]):
                v = m.group(1)
                if v == "--":
                    continue
                if v.startswith("-"):
                    rows.add(item, v, "", g.ref(a + m.start()), "define", "parsed by hand")
                else:
                    rows.add(item, "argument", v, g.ref(a + m.start()), "define", "keyword argument")
    return done, len(cmds)


def values(cx, rows, files):
    """values held in tables or parsed outside an option case"""
    def body(path, fn):
        f = files.get(path)
        if not f or fn not in f.funcs:
            die("no %s in %s" % (fn, path))
        return (f,) + f.funcs[fn]

    f = files["common/fsfeatures.c"]
    for table, targets in (("mkfs_features", [("mkfs.btrfs", "-O"), ("btrfs-convert", "-O")]),
                           ("runtime_features", [("mkfs.btrfs", "-R")])):
        m = re.search(r"struct\s+btrfs_feature\s+%s\[\]\s*=\s*\{" % table, f.mt)
        if not m:
            die("no " + table)
        e = f.close(m.end() - 1)
        blk = f.ct[m.end():e]
        ents = list(re.finditer(r'\.name\s*=\s*"([^"]+)"', blk))
        if len(ents) != len(re.findall(r"\.desc\s*=", blk)):
            die("feature count mismatch in " + table)
        for i, x in enumerate(ents):
            seg = blk[x.end():ents[i + 1].start() if i + 1 < len(ents) else len(blk)]
            off = m.end() + x.start()
            note = []
            flags = re.findall(r"BTRFS_FEATURE_(INCOMPAT|COMPAT_RO|RUNTIME)_(\w+)", seg.split(".desc")[0])
            note += sorted({"%s_%s" % p for p in flags})
            for kind, maj, mnr, pat in re.findall(r"VERSION_TO_STRING\d\((\w+),\s*(\d+),\s*(\d+)(?:,\s*(\d+))?", seg):
                note.append("%s %s.%s%s" % (kind, maj, mnr, "." + pat if pat else ""))
            if "VERSION_ALIAS" in seg:
                note.append("alias")
            note.append(f.note(off))
            note.append("^name disables")
            for item, grp in targets:
                rows.add(item, grp, x.group(1), f.ref(off), "table", "; ".join(y for y in note if y))
    v = files["kernel-shared/volumes.c"]
    prof = list(re.finditer(r'\.upper_name\s*=\s*"([^"]+)"', v.ct))
    if not prof:
        die("no profile names")
    for x in prof:
        for grp in ("-d", "-m"):
            rows.add("mkfs.btrfs", grp, x.group(1).lower(), v.ref(x.start()), "table", "profile name, case insensitive")
    for x in prof:
        rows.add("btrfs balance start", "-d", "convert=" + x.group(1).lower(), v.ref(x.start()), "table",
                 "filter value; also -m, -s")
    pu = files["common/parse-utils.c"]
    for m in cx.literals(pu, "parse_csum_type", set()):
        for item, grp in (("mkfs.btrfs", "--checksum"), ("mkfs.btrfs", "--csum")):
            rows.add(item, grp, m[0], m[1].ref(m[2]), "define", "checksum name")
    f, a, b = body("cmds/balance.c", "parse_filters")
    for m in re.finditer(r'strcmp\s*\(\s*name\s*,\s*"(\w+)"', f.ct[a:b]):
        for grp in ("-d", "-m", "-s"):
            rows.add("btrfs balance start", grp, m.group(1), f.ref(a + m.start()), "define", "balance filter")
    f, a, b = body("mkfs/main.c", "parse_subvolume")
    for m in re.finditer(r'"([\w-]+):"', f.ct[a:b]):
        rows.add("mkfs.btrfs", "--subvol", m.group(1), f.ref(a + m.start()), "define", "TYPE: prefix of the path; long of -u")
        rows.add("mkfs.btrfs", "-u", m.group(1), f.ref(a + m.start()), "define", "TYPE: prefix of the path")
    f = files["cmds/property.c"]
    m = re.search(r"prop_handlers\[\]\s*=\s*\{", f.mt)
    if not m:
        die("no prop_handlers")
    for x in re.finditer(r'\.name\s*=\s*"(\w+)"|\{\s*"(\w+)"', f.ct[m.end():f.close(m.end() - 1)]):
        for verb in ("get", "set"):
            rows.add("btrfs property " + verb, "argument", x.group(1) or x.group(2), f.ref(m.end() + x.start()),
                     "table", "property name")
    f, a, b = body("cmds/property.c", "parse_args")
    for m in re.finditer(r'strcmp\s*\(\s*type_str\s*,\s*"(\w+)"', f.ct[a:b]):
        for verb in ("get", "set", "list"):
            rows.add("btrfs property " + verb, "-t", m.group(1), f.ref(a + m.start()), "define", "object type")
    f = files["btrfs-corrupt-block.c"]
    n = 0
    for fn, (a, b) in f.funcs.items():
        k = re.fullmatch(r"convert_(\w+)_field", fn)
        if k:
            for m in re.finditer(r'strncmp\s*\(\s*field\s*,\s*"(\w+)"', f.ct[a:b]):
                rows.add("btrfs-corrupt-block", "-f", "%s.%s" % (k.group(1), m.group(1)), f.ref(a + m.start()),
                         "define", "field name of the %s target (value = target.field)" % k.group(1))
                n += 1
    if not n:
        die("no corrupt-block fields")


def doc_check(src, rows):
    docs, code = {}, {}
    for r in rows.d.values():
        item, group = r[0], r[1]
        if not group.startswith("-"):
            continue
        w = item.split()
        name = item if len(w) == 1 else ("btrfs-" + ("inspect-internal" if w[1] == "inspect-internal" else w[1]))
        code.setdefault(name, set()).update([group] + re.findall(r"long (--[\w-]+)", r[6]))
    lines = []
    for name, opts in sorted(code.items()):
        t = src.read("Documentation/%s.rst" % name)
        if t is None:
            lines.append("%s: no Documentation/%s.rst" % (name, name))
            continue
        for inc in re.findall(r"^\.\. include:: (ch-[\w-]+\.rst)", t, re.M):
            t += src.read("Documentation/" + inc) or ""
        doc = set()
        for l in re.findall(r"^[ \t]*(-{1,2}[A-Za-z0-9][^\n]*)$", t, re.M):
            doc.update(re.findall(r"(?:^|[ ,|])(--?[A-Za-z0-9][\w-]*)", l.split("  ")[0]))
        lines.append("%s: code not doc: %s | doc not code: %s" % (
            name, " ".join(sorted(opts - doc)) or "-", " ".join(sorted(doc - opts)) or "-"))
    return lines


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src-root", default=os.environ.get("CORPUS_SRC") or os.path.expanduser("~/.cache/corpus-src"))
    ap.add_argument("--out", required=True)
    ap.add_argument("--at-tag", default="")
    ap.add_argument("--doc-diff", default=None)
    a = ap.parse_args()
    tag = PINNED
    for kv in a.at_tag.split(","):
        if kv.startswith("btrfs-progs="):
            tag = kv.split("=", 1)[1]
    src = Src(a.src_root, tag)
    names = [x for x in src.files() if x.endswith(".c") and x.split("/")[0] not in ("tests", "libbtrfsutil", "Documentation")]
    files = {}
    for x in names:
        t = src.read(x)
        if t is None:
            die("cannot read %s at %s" % (x, tag))
        files[x] = File(x, t)
    rows = Rows()
    cx = Ctx(files)
    if tag != PINNED:
        for p, f in files.items():
            if GETOPT.search(f.ct):
                scan_region(cx, rows, p[:-2], f, 0, len(f.ct))
        if not rows.d:
            rows.add("btrfs-progs", "", "", "", "table", "not present at " + tag)
        rows.write(a.out)
        print("tag %s rows %d (by source file); getopt calls %d" % (tag, len(rows.d), len(cx.calls)))
        return
    for p, item in TOOLS.items():
        if p not in files:
            die("missing " + p)
        rows.add(item, "", "", "btrfs-progs:%s:1" % p, "table", "standalone tool")
        scan_region(cx, rows, item, files[p], 0, len(files[p].ct))
    cmd_files = {p: f for p, f in files.items() if p.startswith("cmds/") or p == "check/main.c"}
    done, defined = do_commands(cx, rows, cmd_files)
    values(cx, rows, files)
    scope = list(TOOLS) + list(cmd_files)
    plain = sum(len(GETOPT.findall(files[p].ct)) for p in scope)
    nlong = sum(len(re.findall(r'\{\s*"[^"\n]*"\s*,\s*(?:\w+_argument|[012])\s*,', files[p].ct)) for p in scope)
    bad = []
    if plain != len(cx.calls):
        bad.append("getopt calls %d vs attributed %d" % (plain, len(cx.calls)))
        for p in scope:
            for m in GETOPT.finditer(files[p].ct):
                if (p, m.start()) not in cx.calls:
                    bad.append("unattributed " + files[p].ref(m.start()))
    if nlong != len(cx.longs):
        bad.append("long entries %d vs parsed %d" % (nlong, len(cx.longs)))
        for p in scope:
            for m in LONG.finditer(files[p].ct):
                if (p, m.start()) not in cx.longs:
                    bad.append("unparsed " + files[p].ref(m.start()))
    if done != defined:
        bad.append("commands %d vs %d" % (done, defined))
    doc = doc_check(src, rows)
    if a.doc_diff:
        open(a.doc_diff, "w", encoding="utf-8").write("\n".join(doc) + "\n")
    if bad:
        for b in bad[:30]:
            print("SELFCHECK MISMATCH: " + b, file=sys.stderr)
        sys.exit(1)
    rows.write(a.out)
    per = {}
    for r in rows.d.values():
        k = r[0] if len(r[0].split()) == 1 else " ".join(r[0].split()[:2])
        per[k] = per.get(k, 0) + 1
    print("tag %s rows %d: %s" % (tag, len(rows.d), ", ".join("%s=%d" % kv for kv in sorted(per.items()))))
    print("selfcheck ok: getopt calls %d, long entries %d, commands %d" % (plain, nlong, defined))


if __name__ == "__main__":
    main()
