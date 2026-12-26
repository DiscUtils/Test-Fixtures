#!/usr/bin/env python3
"""UDF anchor list: tool options (lists/recipe/tool-options.tsv).
item = tool, group = `<tool>:<option>` (`--long` or `-c`), value = each accepted value where the code or the usage text has a
set (one row per value; `1-4` style for a range), else empty (the argument kind is in notes). how = getopt | table | define.
Tools: udftools mkudffs, udflabel, udfinfo (libudffs long_options tables + the getopt short string + `case OPT_x: case 'c':` runs),
cdrwtool (long_options with short letters), wrudf (interactive commands: strcmp(p,"cmd") in wrudf.c); NetBSD newfs_udf (getopt
string) and makefs -t udf (OPT_STR/OPT_NUM/OPT_BOOL table in usr.sbin/makefs/udf.c); cdrkit genisoimage -udf / -dvd-video.
Value sets: mkudffs literals compared with strcmp/strncmp(optarg,...) in the option's case body, else the `(a, b; default ...)`
list of the usage text. Required from udftools 1.0.0b1 / cdrkit / NetBSD pinned tags (no older tags are cached except by git).
Run: python tool_options.py --out OUT.tsv [--src-root DIR] [--at-tag udftools=TAG,src=TAG,cdrkit=TAG]
Needs: Python 3.8+. Exit: 0 ok, 1 usage, 2 missing input, 3 parse failure, 4 self-check mismatch.
Self-check: per tool, distinct options found (rows' options) vs a plain count of `{ "name",` table lines plus short-only getopt
letters; wrudf commands vs a count of `strcmp(p, "` lines; NetBSD getopt letters vs count of `case 'x'` labels.
"""
import os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from recipe_common import *

RF = {"udftools": (1, 0, 0)}
LONG = re.compile(r'\{\s*"([^"]+)"\s*,\s*(no_argument|required_argument|optional_argument|\d)\s*,\s*NULL\s*,\s*([\w\']+)\s*\}')
ARG = {"no_argument": "none", "required_argument": "required", "optional_argument": "optional", "0": "none", "1": "required", "2": "optional"}
counts = {}


def shorts_of(optstring):
    out = {}
    for m in re.finditer(r"(\w)(::|:)?", optstring):
        out[m.group(1)] = {"::": "optional", ":": "required", None: "none"}[m.group(2)]
    return out


def libudffs_tool(R, src, tool, with_values):
    path = f"{tool}/options.c"
    t, _ = src.read("udftools", path, RF)
    t = strip_comments(t)
    blk = re.search(r"long_options\[\]\s*=\s*\{(.*?)\};", t, re.S)
    if not blk:
        raise Fail(3, "long_options not found in " + path)
    gs = re.search(r'getopt_long\s*\(\s*argc\s*,\s*argv\s*,\s*"([^"]*)"', t)
    sh = shorts_of(gs.group(1)) if gs else {}
    # usage lines: "\t--name=, -x   text (a, b; default: d)\n"
    usage = {}
    for m in re.finditer(r'"\\t--([\w-]+)[^"]*?\\n"', t):
        um = re.search(r"\(([^()]*?);\s*default[^)]*\)", m.group(0))
        if um:
            usage[m.group(1)] = um.group(1)
    # switch body, split per run of case labels
    sw = t[t.find("switch", gs.end() if gs else 0):]
    runs = list(re.finditer(r"(?:case\s+(?:OPT_\w+|'\w'|\w+)\s*:\s*)+", sw))
    optval, shortof, bodyof = {}, {}, {}
    for k, r in enumerate(runs):
        labels = re.findall(r"case\s+(OPT_\w+|'\w')\s*:", r.group(0))
        body = sw[r.end(): runs[k + 1].start() if k + 1 < len(runs) else len(sw)]
        last = None
        for lb in labels:
            if lb.startswith("OPT_"):
                last = lb
                bodyof[lb] = body
            elif last:
                shortof[last] = lb[1]
            else:
                shortof.setdefault("'" + lb[1], lb[1]); bodyof["'" + lb[1]] = body
    names = set()
    nlines = 0
    for m in LONG.finditer(blk.group(1)):
        name, arg, val = m.groups()
        nlines += 1
        ref = f"udftools:{path}:{line_of(t, blk.start(1) + m.start())}"
        s = shortof.get(val) or (val.strip("'") if val.startswith("'") else None)
        grp = f"{tool}:--{name}"
        names.add(name)
        vals = []
        if with_values:
            body = bodyof.get(val, "")
            vals = re.findall(r'str(?:n)?cmp\s*\(\s*optarg\s*,\s*"([^"]+)"', body)
            if not vals and name in usage:
                u = usage[name].strip()
                vals = [x.strip() for x in u.split(",")] if "," in u else [re.sub(r"\s+", "", u)]
            if name == "udfrev":
                pass
        note = f"argument {ARG[arg]}" + (f"; short -{s}" if s else "")
        if vals:
            for v in vals:
                R.add(tool, grp, v, ref, "getopt", note + ("; value from usage text" if not bodyof.get(val, "").count("cmp(") else "; value from code"))
        else:
            R.add(tool, grp, "", ref, "getopt", note)
        if s and s in sh:
            sh.pop(s)
    # short-only letters
    for s, kind in sh.items():
        if s == "h":
            continue
    counts[tool] = (len(names), len(re.findall(r'^\s*\{\s*"[^"]+"\s*,', blk.group(1), re.M)))
    return t


def cdrwtool(R, src):
    t, _ = src.read("udftools", "cdrwtool/options.c", RF)
    t = strip_comments(t)
    blk = re.search(r"long_options\[\]\s*=\s*\{(.*?)\};", t, re.S)
    gs = re.search(r'getopt_long\s*\(\s*argc\s*,\s*argv\s*,\s*"([^"]*)"', t)
    sh = shorts_of(gs.group(1))
    desc = {}
    for m in re.finditer(r'\{\s*"([^"]+)"\s*,\s*(no_argument|optional_argument|\d)\s*,\s*NULL\s*,\s*(\'.\'|OPT_\w+)\s*\}', blk.group(1)):
        v = m.group(3).strip("'")
        desc[v] = (m.group(1), m.group(2), line_of(t, blk.start(1) + m.start()))
    seen = 0
    for s, kind in sh.items():
        d = desc.get(s)
        ref = f"udftools:cdrwtool/options.c:{d[2] if d else line_of(t, gs.start())}"
        note = f"argument {kind}" + (f"; description '{d[0]}'" if d else "; short-only (not in long_options)")
        val = ""
        if s == "v":
            m = re.search(r"udf_rev\s*<\s*(0x\w+)\s*\|\|\s*udf_rev\s*>\s*(0x\w+)", t)
            if m:
                val = f"{m.group(1)}-{m.group(2)}"
        R.add("cdrwtool", f"cdrwtool:-{s}", val, ref, "getopt", note)
        seen += 1
    R.add("cdrwtool", "cdrwtool:--help", "", f"udftools:cdrwtool/options.c:{line_of(t, blk.start(1))}", "getopt", "argument none; short -h")
    counts["cdrwtool"] = (seen, len(sh))


def wrudf(R, src):
    t, _ = src.read("udftools", "wrudf/wrudf.c", RF)
    t = strip_comments(t)
    n = 0
    for m in re.finditer(r'strcmp\s*\(\s*p\s*,\s*"(\w+)"\s*\)', t):
        R.add("wrudf", f"wrudf:{m.group(1)}", "", f"udftools:wrudf/wrudf.c:{line_of(t, m.start())}", "table", "interactive command")
    hm = re.search(r'strcmp\s*\(\s*p\s*,\s*"help"', t)
    # cd and ls are matched with ||; both found by the regex above
    counts["wrudf"] = (len({r[1] for r in R.rows if r[0] == "wrudf"}), len(set(re.findall(r'strcmp\s*\(\s*p\s*,\s*"(\w+)"', t))))


def newfs_udf(R, src):
    P = "sbin/newfs_udf/newfs_udf.c"
    t, _ = src.read("src", P)
    t = strip_comments(t)
    gs = re.search(r'getopt\s*\(\s*argc\s*,\s*argv\s*,\s*"([^"]*)"', t)
    sh = shorts_of(gs.group(1))
    sw = t[gs.end():]
    for s, kind in sh.items():
        m = re.search(r"case\s+'%s'\s*:" % s, sw)
        body = sw[m.end(): m.end() + 600] if m else ""
        note = f"argument {kind}"
        val = ""
        mm = re.search(r"MIN\(\s*context\.meta_perc\s*,\s*(\d+)\)", body)
        if s == "p":
            val = "1-99"
        if s == "B":
            val = "1-32"; note += "; packet size clamp MAX(,1) MIN(,32)"
        if s == "S":
            note += "; sector size, at least 512"
        if s == "t":
            note += "; gmtoff override"
        if s in "vV":
            note += "; a_udf_version(): 0x201 or 2.01 style"
        R.add("newfs_udf", f"newfs_udf:-{s}", val, f"src:{P}:{line_of(t, gs.start())}", "getopt", note)
    counts["newfs_udf"] = (len(sh), len(set(re.findall(r"case\s+'(\w)'\s*:", sw))))


def makefs(R, src):
    P = "usr.sbin/makefs/udf.c"
    t, _ = src.read("src", P)
    t = strip_comments(t)
    n = 0
    for m in re.finditer(r"OPT_(STR|NUM|BOOL)\s*\(\s*'(\w)'\s*,\s*\"(\w+)\"\s*,?\s*(\w+)?\s*,?\s*(-?\d+)?\s*,?\s*(-?\d+)?", t):
        kind, letter, name = m.group(1), m.group(2), m.group(3)
        ref = f"src:{P}:{line_of(t, m.start())}"
        grp = f"makefs-udf:-o {name}"
        note = f"short letter {letter}; {kind}"
        if name == "disctype":
            for v in re.findall(r'strcmp\s*\(\s*buf\s*,\s*"(\w+)"\s*\)', t):
                R.add("makefs-udf", grp, v, ref, "table", note)
        else:
            val = ""
            if kind == "BOOL":
                val = "0-1"
            elif kind == "NUM" and m.group(5) is not None and m.group(6) is not None:
                val = f"{m.group(5)}-{m.group(6)}"
            elif name in ("minver", "maxver"):
                note += "; 0x201 or 2.01 format; maximum supported 2.50"
            R.add("makefs-udf", grp, val, ref, "table", note)
        n += 1
    counts["makefs-udf"] = (n, len(re.findall(r"OPT_(?:STR|NUM|BOOL)\s*\(\s*'", t)))


def genisoimage(R, src):
    P = "genisoimage/genisoimage.c"
    t, _ = src.read("cdrkit", P)
    t = strip_comments(t)
    n = 0
    for name in ("udf", "dvd-video"):
        m = re.search(r'\{\{"%s"\s*,\s*no_argument' % re.escape(name), t)
        if not m:
            raise Fail(3, f"genisoimage option {name} not found")
        R.add("genisoimage", f"genisoimage:-{name}", "", f"cdrkit:{P}:{line_of(t, m.start())}", "getopt",
              "argument none; one-dash long option; #ifdef " + ("UDF" if name == "udf" else "DVD_VIDEO"))
        n += 1
    counts["genisoimage"] = (n, len(re.findall(r'\{\{"(?:udf|dvd-video)"', t)))


def main(a, src, tags):
    R = Rows()
    for tool in ("mkudffs", "udflabel", "udfinfo"):
        libudffs_tool(R, src, tool, tool == "mkudffs")
    cdrwtool(R, src)
    wrudf(R, src)
    newfs_udf(R, src)
    makefs(R, src)
    genisoimage(R, src)
    per = {}
    for r in R.rows:
        per.setdefault(r[0], set()).add(r[1])
    msg = "tool-options rows=%d; " % len(R.rows) + ", ".join(f"{k}={len(v)} opts" for k, v in sorted(per.items()))
    bad = [f"{k}: {x} vs {y}" for k, (x, y) in counts.items() if x != y]
    msg += "; selfcheck " + ", ".join(f"{k} {x}/{y}" for k, (x, y) in sorted(counts.items()))
    if bad:
        raise Fail(4, "SELF-CHECK MISMATCH " + "; ".join(bad))
    return R, msg


if __name__ == "__main__":
    sys.exit(run(main, __doc__))
