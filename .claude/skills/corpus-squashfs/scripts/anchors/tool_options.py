#!/usr/bin/env python3
"""tool_options.py - list the command-line options of the squashfs tools, the pseudo-file definition syntax and the
mksquashfs action keywords (anchor list recipe/tool-options) into a TSV.

Run:    python -I tool_options.py --out OUT.tsv [--src-root DIR]
            [--squashfs-tools-tag 4.7.5] [--squashfs-tools-ng-tag v1.3.2] [--at-tag TAG | NAME=TAG,NAME=TAG]
        (intended home: .claude/skills/corpus-squashfs/scripts/anchors/tool_options.py)
        --at-tag reruns at another release (bare TAG applies to each source that has that directory; NAME is
        squashfs-tools or squashfs-tools-ng); refs then carry @TAG. REQUIRED_FROM is empty: every input exists at both
        pinned tags, so any missing input exits non-zero.
Needs:  Python 3.8+, standard library only. Sources at <src-root>/<name>/<tag> (src-root defaults to $CORPUS_SRC or
        ~/.cache/corpus-src).
Output: TSV  item<TAB>group<TAB>value<TAB>key<TAB>ref<TAB>how<TAB>notes  (key = item|group|value), sorted by group, item.
        Groups: mksquashfs, sqfstar, unsquashfs (strcmp(argv[i], "-x") chains; value = <arg> if the name is in the tool's
        option_table of options with an argument, else none), mksquashfs-comp:<name> (compressor -X options, value from
        argv[1] use), mksquashfs-comp-names (-comp values), mksquashfs-pseudo-type (-p/-pf type letters),
        mksquashfs-action (action_table), mksquashfs-test (test_table), mksquashfs-test-type (type test letters),
        gensquashfs-filelist (file listing keywords), and gensquashfs, tar2sqfs, sqfs2tar, rdsquashfs, sqfsdiff
        (getopt_long tables: item = --long (or -s if short only), value = <arg>|none|[arg] plus the short letter).
Method: option names are string literals in the C text; each option-parsing function is cut out by its header line and
        scanned with regular expressions (no struct layout is involved). Self-check: pass 2 counts the same items from
        a whitespace-flattened copy of the region (strcmp literals), from `{ "name",` initializer lines (tables) and
        from ':' parsing of short_opts (getopt); it must equal pass 1 per group.
Exit:   0 on success; 1 on a missing input, missing table, self-check mismatch or timeout (600 s total).
"""
import argparse
import os
import re
import subprocess
import sys
import time

T0 = time.time()
PINNED = {"squashfs-tools": "4.7.5", "squashfs-tools-ng": "v1.3.2"}
# first release of an input: before it a missing input gives one "not present at <tag>" row (only with --at-tag)
REQUIRED_FROM = {("squashfs-tools", "sqfstar"): "4.5"}
# squashfs-tools-ng v0.1 (before bin/<tool>/): tool -> source file of its getopt tables; other tools did not exist yet
NG_LEGACY_TOOLS = {"gensquashfs": "mkfs/options.c", "rdsquashfs": "unpack/rdsquashfs.c"}
NG_LEGACY_FILELIST = "lib/fstree/fstree_from_file.c"
ROWS = []
KEYS = set()
AT = {}
TAGS = {}


class Fail(Exception):
    pass


def vkey(tag):
    return tuple(int(x) for x in re.findall(r"\d+", tag))


def before(name, first):
    """True when --at-tag put this source at a release older than `first`."""
    return name in AT and vkey(TAGS[name]) < vkey(first)


def read(root, name, path):
    d = os.path.join(root, name, TAGS[name])
    p = os.path.join(d, path)
    if time.time() - T0 > 600:
        raise Fail("timeout")
    if not os.path.isfile(p):
        # sparse checkouts lack some directories: read the committed file from the tree's git repository
        r = subprocess.run(["git", "-C", d, "show", "HEAD:" + path], capture_output=True) \
            if os.path.exists(os.path.join(d, ".git")) else None
        if r is not None and r.returncode == 0:
            return r.stdout.decode("utf-8", errors="replace")
        raise Fail("missing input %s:%s at %s" % (name, path, TAGS[name]))
    with open(p, encoding="utf-8", errors="replace") as f:
        return f.read()


def ref(name, path, line, sym):
    r = "%s:%s:%d %s" % (name, path, line, sym)
    if name in AT:
        r += "@" + TAGS[name]
    return r


def add(item, group, value, rf, how, notes=""):
    key = "%s|%s|%s" % (item, group, value)
    if key in KEYS:
        return
    KEYS.add(key)
    ROWS.append([item, group, value, key, rf, how.replace("\t", " ").replace("\n", " "), notes])


def lineno(text, pos):
    return text.count("\n", 0, pos) + 1


def snippet(text, pos):
    end = text.find("\n", pos)
    out = []
    for l in text[end + 1:end + 900].split("\n"):
        s = l.strip()
        if not s or s.startswith(("/*", "*", "//")):
            continue
        if "strcmp(argv[i]" in s:
            break
        out.append(s)
        if len(out) >= 3:
            break
    return " ".join(out)[:160]


def table_names(text, name):
    m = re.search(r"\b%s\[\]\s*=\s*\{(.*?)\};" % re.escape(name), text, re.S)
    if not m:
        if name == "option_table" and before("squashfs-tools", "4.5"):
            return None   # 4.4 and older: no option table, options are a strcmp(argv[i], ...) chain only
        raise Fail("table %s not found" % name)
    return set(x.lstrip("-") for x in re.findall(r'"([^"]*)"', m.group(1)))


STR = re.compile(r'strcmp\(\s*argv\[i\]\s*,\s*"(-[A-Za-z][^"]*)"\s*\)')


def argv_chain(root, group, path, start_pat, end_pat, table, counts):
    text = read(root, "squashfs-tools", path)
    s = re.search(start_pat, text, re.M)
    if not s and group == "sqfstar" and before("squashfs-tools", REQUIRED_FROM[("squashfs-tools", "sqfstar")]):
        add("(none)", group, "not present at %s" % TAGS["squashfs-tools"], ref("squashfs-tools", path, 1, "sqfstar"),
            "absent", "first release of sqfstar: %s" % REQUIRED_FROM[("squashfs-tools", "sqfstar")])
        counts[group] = (0, 0)
        return
    if not s:
        raise Fail("region start %s not found in %s" % (start_pat, path))
    e = re.search(end_pat, text[s.end():], re.M) if end_pat else None
    a, b = s.start(), (s.end() + e.start() if e else len(text))
    reg = text[a:b]
    argtab = table_names(text, table)
    seen = {}
    # releases without option_table (4.4): an option takes an argument when the branch it heads steps argv (++i, i++, i + 1);
    # alternatives joined by || share the branch; an option tested in several branches takes an argument if any does
    anyarg = {}
    if argtab is None:
        ms = list(STR.finditer(reg))
        for k, m in enumerate(ms):
            j = k
            while j + 1 < len(ms) and re.fullmatch(r"\s*==\s*0\s*\|\|\s*", reg[ms[j].end():ms[j + 1].start()]):
                j += 1
            body = reg[ms[j].end():(ms[j + 1].start() if j + 1 < len(ms) else len(reg))]
            n = m.group(1)
            anyarg[n] = anyarg.get(n, False) or bool(re.search(r"\+\+i\b|\bi\+\+|\bi\s*\+\s*1\b", body))
    for m in STR.finditer(reg):
        n = m.group(1)
        ln = lineno(text, a + m.start())
        if n in seen:
            seen[n].append(ln)
            continue
        seen[n] = [ln]
        if argtab is None:
            arg = "<arg>" if anyarg[n] else "none"
        else:
            arg = "<arg>" if n.lstrip("-") in argtab else "none"
        add(n, group, arg, ref("squashfs-tools", path, ln, 'strcmp(argv[i], "%s")' % n), snippet(text, a + m.end()))
    for r in ROWS:
        if r[1] == group and len(seen.get(r[0], [])) > 1:
            r[6] = "also tested at lines " + ",".join(map(str, seen[r[0]][1:]))
    flat = re.sub(r"\s+", " ", reg)
    p2 = set(re.findall(r'strcmp\( ?argv\[i\] ?, ?"(-[A-Za-z][^"]*)"', flat))
    counts[group] = (len(seen), len(p2))


def comp_options(root, counts):
    for fn in ("gzip_wrapper.c", "lzma_wrapper.c", "lzma_xz_wrapper.c", "lzo_wrapper.c", "lz4_wrapper.c",
               "xz_wrapper.c", "zstd_wrapper.c"):
        path = "squashfs-tools/" + fn
        text = read(root, "squashfs-tools", path)
        m = re.search(r'\.name\s*=\s*"(\w+)"', text)
        if not m:
            raise Fail("no .name in " + path)
        cn = m.group(1)
        add(cn, "mksquashfs-comp-names", "-comp " + cn, ref("squashfs-tools", path, lineno(text, m.start()), ".name"),
            "value of -comp selecting the compressor",
            "lzma has two wrappers (lzma_wrapper.c, lzma_xz_wrapper.c); which one is built depends on the Makefile" if cn == "lzma" else "")
        ms = list(re.finditer(r'strcmp\(\s*argv\[0\]\s*,\s*"(-X[^"]+)"\s*\)', text))
        for i, mm in enumerate(ms):
            end = ms[i + 1].start() if i + 1 < len(ms) else mm.end() + 2500
            body = text[mm.end():end]
            f = re.search(r"\n}\n", body)
            if f:
                body = body[:f.start()]
            arg = "<arg>" if "argv[1]" in body else "none"
            add(mm.group(1), "mksquashfs-comp:" + cn, arg,
                ref("squashfs-tools", path, lineno(text, mm.start()), 'strcmp(argv[0], "%s")' % mm.group(1)),
                "compressor option of %s, given after -comp %s" % (cn, cn))
        counts["comp:" + cn + ":" + fn] = (len(set(x.group(1) for x in ms)),
                                          len(set(re.findall(r'argv\[0\]\s*,\s*"(-X[^"]+)"', text))))


def pseudo(root, counts):
    path = "squashfs-tools/pseudo.c"
    text = read(root, "squashfs-tools", path)
    n = 0
    if not re.search(r"is_original_def\(char type\)", text) and before("squashfs-tools", "4.5"):
        # 4.4 and older: no type-letter tables; the letters are the `case 'x':` labels of switch(type) in read_pseudo_def
        seg = re.search(r"^int read_pseudo_def\(.*?\n}\n", text, re.S | re.M)
        if not seg:
            raise Fail("read_pseudo_def not found")
        base = lineno(text, seg.start())
        letters = {}
        for mm in re.finditer(r"\bcase '(\w)':|\btype == '(\w)'", seg.group(0)):
            c = mm.group(1) or mm.group(2)
            letters.setdefault(c, base + seg.group(0).count("\n", 0, mm.start()))
        for c, ln in letters.items():
            add(c, "mksquashfs-pseudo-type", "read_pseudo_def", ref("squashfs-tools", path, ln, "read_pseudo_def"),
                "type char tested in read_pseudo_def (this release has no is_original_def/is_extended_def tables)",
                "b/c: major minor follow; f: command follows; s: symlink target follows")
        counts["pseudo"] = (len(letters), len(set(c for t in re.findall(r"\bcase '(\w)':|\btype == '(\w)'", seg.group(0)) for c in t if c)))
        return
    for fn, note in (("is_original_def", "original -p/-pf type letter (name type mode uid gid ...)"),
                     ("is_extended_def", "extended (uppercase) type letter, new argument syntax")):
        m = re.search(r'%s\(char type\)\s*\{.*?valid_type\[\]\s*=\s*"(\w+)"' % fn, text, re.S)
        if not m:
            raise Fail("pseudo %s not found" % fn)
        ln = lineno(text, m.start(1))
        for c in m.group(1):
            add(c, "mksquashfs-pseudo-type", fn, ref("squashfs-tools", path, ln, fn), note,
                "b/c: major minor follow; i: s or f follows; f: command follows; s: symlink target follows; d,m: nothing"
                if fn == "is_original_def" and c == "b" else "")
            n += 1
    seg = re.search(r"static int read_pseudo_def\(.*?\n}\n", text, re.S)
    if not seg:
        raise Fail("read_pseudo_def not found")
    base = lineno(text, seg.start())
    meaning = {"x": "xattr definition (path x name=value)", "l": "hard link definition", "h": "hard link (follow) definition",
               "L": "link definition (extended)", "d": "directory pseudo definition", "D": "directory definition (extended)"}
    for mm in re.finditer(r"type == '(\w)'", seg.group(0)):
        c = mm.group(1)
        ln = base + seg.group(0).count("\n", 0, mm.start())
        add(c, "mksquashfs-pseudo-type", "read_pseudo_def", ref("squashfs-tools", path, ln, "read_pseudo_def"),
            meaning.get(c, "type char tested in read_pseudo_def"), "arguments: see read_pseudo_def_link / pseudo_xattr.c")
        n += 1
    p2 = sum(len(x) for x in re.findall(r'valid_type\[\]\s*=\s*"(\w+)"', text)) + len(re.findall(r"type == '\w'", seg.group(0)))
    counts["pseudo"] = (n, p2)


def actions(root, counts):
    path = "squashfs-tools/action.c"
    text = read(root, "squashfs-tools", path)
    specs = (("action_table", "mksquashfs-action",
              r'\{\s*"(\w[\w-]*)",\s*(\w+),\s*(-?\d+),\s*(\w+),\s*(\w+),\s*(\w+)\s*\}'),
             ("test_table", "mksquashfs-test",
              r'\{\s*"(\w[\w-]*)",\s*(-?\d+),\s*(\w+),\s*(\w+)(?:,\s*(\d))?(?:,\s*(\d))?\s*\}'))
    for tbl, grp, pat in specs:
        m = re.search(r"^static struct \w+ %s\[\] = \{(.*?)^\};" % tbl, text, re.S | re.M)
        if not m:
            raise Fail(tbl + " not found")
        a0 = m.start(1)
        n = 0
        for mm in re.finditer(pat, m.group(1)):
            ln = lineno(text, a0 + mm.start())
            if tbl == "action_table":
                add(mm.group(1), grp, "args=" + mm.group(3), ref("squashfs-tools", path, ln, tbl),
                    "action enum %s, applies to %s (negative args = at least that many), parse fn %s, run fn %s"
                    % (mm.group(2), mm.group(4), mm.group(5), mm.group(6)))
            else:
                add(mm.group(1), grp, "args=" + mm.group(2), ref("squashfs-tools", path, ln, tbl),
                    "test fn %s, arg parser %s" % (mm.group(3), mm.group(4)),
                    "table flags: %s %s" % (mm.group(5) or "", mm.group(6) or ""))
            n += 1
        counts[grp] = (n, len(re.findall(r'^\s*\{ "\w[\w-]*",', m.group(1), re.M)))
    m = re.search(r"(?:static )?struct type_entry type_table\[\] = \{(.*?)\};", text, re.S)
    if not m:
        raise Fail("type_table not found")
    a0 = m.start(1)
    n = 0
    for mm in re.finditer(r"\{\s*(S_IF\w+),\s*'(\w)'\s*\}", m.group(1)):
        add(mm.group(2), "mksquashfs-test-type", "type=" + mm.group(2),
            ref("squashfs-tools", path, lineno(text, a0 + mm.start()), "type_table"),
            "argument of the type() test: %s" % mm.group(1))
        n += 1
    counts["test-type"] = (n, len(re.findall(r"S_IF\w+,\s*'", m.group(1))))


def ng_legacy(root):
    d = os.path.join(root, "squashfs-tools-ng", TAGS["squashfs-tools-ng"])
    return os.path.isfile(os.path.join(d, "include/squashfs.h")) and not os.path.isdir(os.path.join(d, "include/sqfs"))


def getopt_tool(root, tool, counts):
    path = "bin/%s/options.c" % tool
    if not os.path.isfile(os.path.join(root, "squashfs-tools-ng", TAGS["squashfs-tools-ng"], path)) and ng_legacy(root):
        # v0.1: no bin/<tool>/; gensquashfs and rdsquashfs are in mkfs/ and unpack/, the other tools did not exist yet
        if tool not in NG_LEGACY_TOOLS:
            add("(none)", tool, "not present at %s" % TAGS["squashfs-tools-ng"],
                ref("squashfs-tools-ng", "bin/%s/options.c" % tool, 1, tool), "absent", "this tool did not exist yet")
            counts[tool] = (0, 0)
            return
        path = NG_LEGACY_TOOLS[tool]
    text = read(root, "squashfs-tools-ng", path)
    m = re.search(r"struct option long_opts\[\]\s*=\s*\{(.*?)\};", text, re.S)
    sm = re.search(r"short_opts\s*=\s*((?:\s*(?:\"[^\"]*\"|#[^\n]*))+)\s*;", text)
    if not m or not sm:
        raise Fail("getopt tables of %s not found" % tool)
    cond = {}
    shorts = ""
    cur = None
    for l in sm.group(1).split("\n"):
        l = l.strip()
        if l.startswith("#if"):
            cur = l
        elif l.startswith("#endif"):
            cur = None
        elif l.startswith('"'):
            s = l.strip('"')
            shorts += s
            if cur:
                for c in re.findall(r"[A-Za-z]", s):
                    cond[c] = cur
    sh = {}
    for mm in re.finditer(r"([A-Za-z])(:?)", shorts):
        sh[mm.group(1)] = mm.group(2) == ":"
    a0 = m.start(1)
    used = set()
    n = 0

    def how_of(val):
        cm = re.search(r"case\s+%s\s*:\s*(.*?)(?:break;|\n\t\tcase|\Z)" % re.escape(val), text, re.S)
        return re.sub(r"\s+", " ", cm.group(1)).strip()[:140] if cm else ""

    for mm in re.finditer(r"\{\s*\"([\w-]+)\"\s*,\s*(\w+)\s*,\s*NULL\s*,\s*('?\\?\w+'?)\s*\}", m.group(1)):
        name, ha, val = mm.groups()
        ln = lineno(text, a0 + mm.start())
        form = {"no_argument": "none", "required_argument": "<arg>", "optional_argument": "[arg]"}[ha]
        s = ""
        c = None
        if val.startswith("'"):
            c = val.strip("'")
            used.add(c)
            s = " (-%s)" % c
            if c not in sh:
                s += " (short letter absent from short_opts)"
        add("--" + name, tool, form + s, ref("squashfs-tools-ng", path, ln, "long_opts"), how_of(val),
            ("conditional: " + cond[c]) if c in cond else "")
        n += 1
    for c, arg in sh.items():
        if c in used:
            continue
        add("-" + c, tool, "<arg>" if arg else "none", ref("squashfs-tools-ng", path, lineno(text, sm.start()), "short_opts"),
            how_of("'%s'" % c), ("short only; conditional: " + cond[c]) if c in cond else "short only")
        n += 1
    p2 = len(re.findall(r'^\s*\{ "[\w-]+",', m.group(1), re.M)) + len([c for c in sh if c not in used])
    counts[tool] = (n, p2)


def filelist(root, counts):
    path = "bin/gensquashfs/fstree_from_file.c"
    if ng_legacy(root):
        path = NG_LEGACY_FILELIST   # v0.1: library code, hooks are { "keyword", callback } pairs
    text = read(root, "squashfs-tools-ng", path)
    m = re.search(r"file_list_hooks\[\]\s*=\s*\{(.*?)\};", text, re.S)
    if not m:
        raise Fail("file_list_hooks not found")
    a0 = m.start(1)
    n = 0
    if path == NG_LEGACY_FILELIST:
        for mm in re.finditer(r'\{\s*"(\w+)"\s*,\s*(\w+)\s*\}', m.group(1)):
            add(mm.group(1), "gensquashfs-filelist", "callback=" + mm.group(2),
                ref("squashfs-tools-ng", path, lineno(text, a0 + mm.start()), "file_list_hooks"),
                "callback %s" % mm.group(2), "line: <keyword> <path> [mode uid gid] [extra]; see the parser in this file")
            n += 1
        counts["filelist"] = (n, len(re.findall(r'^\s*\{ "\w+",', m.group(1), re.M)))
        return
    for mm in re.finditer(r'\{\s*"(\w+)"\s*,\s*(\w+)\s*,\s*(\w+)\s*,\s*(\w+)\s*,\s*(\w+)\s*,\s*(\w+)\s*\}', m.group(1)):
        add(mm.group(1), "gensquashfs-filelist", "need_extra=" + mm.group(3),
            ref("squashfs-tools-ng", path, lineno(text, a0 + mm.start()), "file_list_hooks"),
            "mode %s, is_glob %s, allow_root %s, callback %s" % (mm.group(2), mm.group(4), mm.group(5), mm.group(6)),
            "line: <keyword> <path> [mode uid gid] [extra]; see the parser in this file")
        n += 1
    counts["filelist"] = (n, len(re.findall(r'^\s*\{ "\w+",', m.group(1), re.M)))


def resolve_tags(a):
    tags = dict(PINNED)
    if a.squashfs_tools_tag:
        tags["squashfs-tools"] = a.squashfs_tools_tag
    if a.squashfs_tools_ng_tag:
        tags["squashfs-tools-ng"] = a.squashfs_tools_ng_tag
    for part in filter(None, (a.at_tag or "").split(",")):
        if "=" in part:
            n, t = part.split("=", 1)
            if n not in tags:
                raise Fail("--at-tag: unknown source " + n)
            cand = [n]
        else:
            t = part
            cand = [x for x in tags if os.path.isdir(os.path.join(a.src_root, x, t))]
            if not cand:
                raise Fail("--at-tag %s: no such tag under %s" % (t, a.src_root))
        for n in cand:
            if not os.path.isdir(os.path.join(a.src_root, n, t)):
                raise Fail("--at-tag: %s has no tag %s" % (n, t))
            tags[n] = t
            AT[n] = t
    return tags


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src-root", default=os.environ.get("CORPUS_SRC") or os.path.join(os.path.expanduser("~"), ".cache", "corpus-src"))
    ap.add_argument("--squashfs-tools-tag")
    ap.add_argument("--squashfs-tools-ng-tag")
    ap.add_argument("--at-tag")
    ap.add_argument("--out", default=".corpus-work/squashfs/lists/recipe/tool-options.tsv")
    a = ap.parse_args()
    try:
        TAGS.update(resolve_tags(a))
        root = a.src_root
        counts = {}
        mk = "squashfs-tools/mksquashfs.c"
        argv_chain(root, "sqfstar", mk, r"^static int sqfstar\(int argc", r"^int main\(int argc", "sqfstar_option_table", counts)
        argv_chain(root, "mksquashfs", mk, r"^int main\(int argc", None, "option_table", counts)
        argv_chain(root, "unsquashfs", "squashfs-tools/unsquashfs.c", r"\A", None, "option_table", counts)
        comp_options(root, counts)
        pseudo(root, counts)
        actions(root, counts)
        for t in ("gensquashfs", "tar2sqfs", "sqfs2tar", "rdsquashfs", "sqfsdiff"):
            getopt_tool(root, t, counts)
        filelist(root, counts)
    except Fail as e:
        print("FAIL:", e, file=sys.stderr)
        return 1
    for g, c in sorted(counts.items()):
        print("selfcheck %-34s pass1=%d pass2=%d %s" % (g, c[0], c[1], "OK" if c[0] == c[1] else "MISMATCH"))
    bad = [g for g, c in counts.items() if c[0] != c[1]]
    if bad:
        print("FAIL: self-check mismatch", bad, file=sys.stderr)
        return 1
    if not ROWS:
        print("FAIL: no rows", file=sys.stderr)
        return 1
    ROWS.sort(key=lambda r: (r[1], r[0]))
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with open(a.out, "w", encoding="utf-8", newline="\n") as f:
        f.write("item\tgroup\tvalue\tkey\tref\thow\tnotes\n")
        for r in ROWS:
            f.write("\t".join(r) + "\n")
    print("rows", len(ROWS))
    return 0


if __name__ == "__main__":
    sys.exit(main())
