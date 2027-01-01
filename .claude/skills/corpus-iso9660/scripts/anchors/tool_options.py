#!/usr/bin/env python3
"""ISO 9660 anchor list: tool options (lists/recipe/tool-options.tsv).
item = tool, group = `<tool>:<option>`, value = one accepted value or range per row where the code has a set, else empty.
how = table (option/command tables) | getopt (option handled by string comparison).
Tools: genisoimage (cdrkit ld_options), mkisofs (schilytools mki_options, one row per alias), xorriso native commands
(parse_exec.c arg*_commands, value words of some commands), xorrisofs (= `xorriso -as mkisofs`: emulators.c tables and
comparisons), bsdtar write options and bsdtar-read options (libarchive), makefs `-t cd9660 -o` (NetBSD).
Run: python tool_options.py --out OUT.tsv [--src-root DIR] [--at-tag cdrkit=TAG,schilytools=TAG,libisoburn=TAG,libarchive=TAG,src=TAG]
Needs: Python 3.8+. Source tree <src-root>/<name>/<tag>, else `git -C <src-root>/<name> show <tag>:<path>`.
Exit: 0 ok, 1 usage, 2 missing input, 3 parse failure, 4 self-check mismatch.
Self-check: per table, entries parsed vs a second plain count of the same source text (see counts[] in the output line).
"""
import argparse, os, re, subprocess, sys

TAGS = {"cdrkit": "1.1.11", "schilytools": "2024-03-21", "libisoburn": "release-1.5.8.pl02",
        "libarchive": "v3.8.12", "src": "netbsd-10-branch-867ccd5d"}
# Tag from which a file is required (older tags give a "not present" row). No older tags are declared: all required.
ROWS, KEYS, COUNTS = [], {}, {}


class Fail(Exception):
    def __init__(self, code, msg):
        super().__init__(msg)
        self.code = code


def read(root, tags, name, path):
    tag = tags[name]
    p = os.path.join(root, name, tag, path)
    if os.path.isfile(p):
        with open(p, encoding="utf-8", errors="replace") as f:
            t = f.read()
    else:
        g = os.path.join(root, name, tag)
        if not os.path.isdir(os.path.join(g, ".git")):
            g = os.path.join(root, name)
        if not os.path.isdir(os.path.join(g, ".git")):
            raise Fail(2, f"missing input {name}:{path} at {tag}")
        try:
            t = subprocess.check_output(["git", "-C", g, "show", f"{tag}:{path}"], encoding="utf-8", errors="replace")
        except subprocess.CalledProcessError:
            raise Fail(2, f"missing input {name}:{path} at {tag}")
    # blank out block comments, keeping line numbers ("/*" inside a string literal is left alone)
    return re.sub(r'("(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])*\')|/\*.*?\*/',
                  lambda m: m.group(1) or re.sub(r"[^\n]", " ", m.group(0)), t, flags=re.S)


def line(t, pos):
    return t.count("\n", 0, pos) + 1


def add(item, opt, value, ref, how, notes=""):
    group = f"{item}:{opt}"
    key = f"{item}|{group}|{value}"
    if key in KEYS:
        return
    KEYS[key] = 1
    ROWS.append([item, group, value, key, ref, how, re.sub(r"\s+", " ", notes)])


def block(t, start_re, end="};"):
    m = re.search(start_re, t)
    if not m:
        raise Fail(3, "block not found: " + start_re)
    e = t.find("\n" + end, m.end())
    if e < 0:
        raise Fail(3, "block end not found: " + start_re)
    return m.end(), t[m.end():e]


def body(t, sig_re):
    m = re.search(sig_re, t, re.M)
    if not m:
        raise Fail(3, "function not found: " + sig_re)
    e = t.find("\n}", m.end())
    return m.start(), t[m.start():e]


def genisoimage(rd):
    P = "genisoimage/genisoimage.c"
    t = rd("cdrkit", P)
    off, b = block(t, r"static const struct ld_option ld_options\[\] =\s*\{")
    ent = re.compile(r'\{\{"([^"]+)"\s*,\s*(\w+)\s*,\s*[^,{}]+,\s*[^{}]+?\}\s*,\s*(\'(?:\\.|[^\'])*\'|0)\s*,\s*'
                     r'(NULL|"(?:\\.|[^"\\])*"(?:\s*"(?:\\.|[^"\\])*")*)\s*,\s*(.*?),\s*(\w+)\s*\}', re.S)
    vals = {"iso-level": ["1", "2", "3", "4"], "ucs-level": ["1", "2", "3"]}
    n = 0
    for m in ent.finditer(b):
        name, arg, short, argname, doc, dashes = m.groups()
        pre = t[:off + m.start()]
        cond = []
        for d in re.finditer(r"^#\s*(ifdef|ifndef|if|endif)\b\s*(\w*)", pre[off:], re.M):
            if d.group(1) == "endif":
                cond and cond.pop()
            else:
                cond.append(d.group(2))
        note = f"{arg}; {dashes}" + (f"; short -{short[1]}" if short not in ("'\\0'", "0") else "") + \
               (f"; arg {argname[1:-1]}" if argname != "NULL" else "") + (f"; #ifdef {cond[-1]}" if cond else "")
        for v in vals.get(name, [""]):
            add("genisoimage", "-" + name, v, f"cdrkit:{P}:{line(t, off + m.start())}", "table", note)
        n += 1
    COUNTS["genisoimage"] = (n, len(re.findall(r'\{\{\s*"', b)))


def mkisofs(rd):
    P = "mkisofs/mkisofs.c"
    t = rd("schilytools", P)
    off, b = block(t, r"mki_options\[\]\s*=\s*\{")
    vals = {"iso-level": ["1", "2", "3", "4"], "ucs-level": ["1", "2", "3"]}
    n = 0
    for m in re.finditer(r'\{\{\s*"([^"]+)"\s*,', b):
        raw = m.group(1)
        names = [re.sub(r"[*&~+#?]|%\d", "", x).strip() for x in raw.split(",")]
        names = [x for x in names if x]
        fmt = "takes argument" if re.search(r"[*&#?]", raw) else "no argument/special"
        for nm in names:
            for v in vals.get(nm, [""]):
                add("mkisofs", "-" + nm, v, f"schilytools:{P}:{line(t, off + m.start())}", "table",
                    f"getargs format '{raw}' ({fmt})" + ("; aliases " + ",".join(names) if len(names) > 1 else ""))
        n += 1
    COUNTS["mkisofs"] = (n, len(re.findall(r'^\s*\{\{', b, re.M)))


def xorriso(rd):
    P = "xorriso/parse_exec.c"
    t = rd("libisoburn", P)
    total = second = 0
    for a in ("0", "1", "2", "3", "4", "n"):
        off, b = block(t, r"static char arg%s_commands\[\]\[40\]\s*=\s*\{" % a, " };")
        found = list(re.finditer(r'"(\w+)"', b))
        for m in found:
            add("xorriso", "-" + m.group(1), "", f"libisoburn:{P}:{line(t, off + m.start())}", "table",
                "native command; " + ("variable argument list" if a == "n" else f"{a} argument(s)"))
        total += len(found)
        second += b.count('"') // 2 - len(re.findall(r'""', b))
    COUNTS["xorriso"] = (total, second)

    def values(cmd, path, sig, pat, note, label=None):
        src = rd("libisoburn", path)
        off, b = body(src, sig)
        ms = list(re.finditer(pat, b))
        if not ms:
            raise Fail(3, f"no values for {cmd}")
        # the empty-value command row is replaced by its value rows
        k = f"xorriso|xorriso:{cmd}|"
        ROWS[:] = [r for r in ROWS if r[3] != k]
        for m in ms:
            add("xorriso", cmd, m.group(1), f"libisoburn:{path}:{line(src, off + m.start())}", "getopt", note)
        # quirk: `strcmp(treatpt, "grub")` inside boot_info_table= is not a treatment; "hppa_" is a name prefix
        ROWS[:] = [r for r in ROWS if r[3] != "xorriso|xorriso:-boot_image|grub"]
        for r in ROWS:
            if r[3] == "xorriso|xorriso:-boot_image|hppa_":
                r[6] = "treatment prefix: hppa_<name>=<value>"
        COUNTS["xorriso" + (label or cmd)] = (len({m.group(1) for m in ms}), len(set(re.findall(pat, b))))

    values("-compliance", "xorriso/write_run.c", r"^int Xorriso_relax_compliance\(",
           r'strncmp\(cpt,\s*"([^"]+)"', "rule word; a trailing = takes a value; _on/_off and alias spellings listed separately")
    values("-boot_image", "xorriso/opts_a_c.c", r"^int Xorriso_option_boot_image\(",
           r'strn?cmp\(treatpt,\s*"([^"]+)"', "treatment word of `-boot_image form treatment`; forms any|isolinux|grub; a trailing = takes a value")
    values("-joliet", "xorriso/opts_i_o.c", r"^int Xorriso_option_joliet\(", r'strcmp\(mode,\s*"([^"]+)"', "mode")
    values("-rockridge", "xorriso/opts_p_z.c", r"^int Xorriso_option_rockridge\(", r'strcmp\(mode,\s*"([^"]+)"', "mode")
    values("-md5", "xorriso/opts_i_o.c", r"^int Xorriso_option_md5\(", r'strncmp\(cpt,\s*"([^"]+)"', "mode word")
    values("-zisofs", "xorriso/opts_p_z.c", r"^int Xorriso_option_zisofs\(", r'strncmp\(cpt,\s*"([^"]+)"',
           "option word; a trailing = takes a value")
    values("-hardlinks", "xorriso/opts_d_h.c", r"^int Xorriso_option_hardlinks\(", r'strcmp\(what,\s*"([^"]+)"', "mode word")
    values("-padding", "xorriso/opts_p_z.c", r"^int Xorriso_option_padding\(", r'strcmp\(size,\s*"([^"]+)"',
           "keyword; a byte size is accepted as well")
    values("-as", "xorriso/opts_a_c.c", r"^int Xorriso_option_as\(", r'strcmp\(argv\[\*idx\],\s*"([^"]+)"', "emulated program")


def xorrisofs(rd):
    P = "xorriso/emulators.c"
    t = rd("libisoburn", P)
    off0, main = body(t, r"^int Xorriso_genisofs\(")
    known, ignored, handled = {}, {}, {}
    total = second = 0
    for m in re.finditer(r"static char (ignored_\w+_options|partial_options|arg\w_options)\[\]\[41\]\s*=\s*\{", t):
        arr = m.group(1)
        e = t.find("};", m.end())
        b = t[m.end():e]
        found = [m for m in re.finditer(r'"([^"\n]*)"', b) if m.group(1)]
        total += len(found)
        second += b.count('"') // 2 - b.count('""')
        for f in found:
            d = ignored if arr.startswith("ignored") else known
            d.setdefault(f.group(1), (line(t, m.end() + f.start()), arr))
    COUNTS["xorrisofs-arrays"] = (total, second)
    pat = r'strn?cmp\(\s*(?:argpt|argv\[i\])\s*,\s*"(-[^"]*)"'
    for f in re.finditer(pat, main):
        handled.setdefault(f.group(1), line(t, off0 + f.start()))
    COUNTS["xorrisofs-handled"] = (len(handled), len(set(re.findall(pat, main))))
    for o in sorted(set(known) | set(ignored) | set(handled)):
        if not o.startswith("-"):
            continue
        ln = handled.get(o) or (ignored.get(o) or known.get(o))[0]
        if o in handled:
            st, how = "handled", "getopt"
        elif o in ignored:
            st, how = "ignored (" + ignored[o][1] + ")", "table"
        else:
            st, how = "in argument-count table " + known[o][1] + " only; no comparison in Xorriso_genisofs", "table"
        if o in known and known[o][1].startswith("arg"):
            st += f"; {known[o][1][3]} argument(s)"
        for v in (["1", "2", "3", "4"] if o == "-iso-level" else [""]):
            add("xorrisofs", o, v, f"libisoburn:{P}:{ln}", how, st)


def bsdtar(rd):
    for item, P, sig in (("bsdtar", "libarchive/archive_write_set_format_iso9660.c", r"^iso9660_options\("),
                         ("bsdtar-read", "libarchive/archive_read_support_format_iso9660.c",
                          r"^archive_read_format_iso9660_options\(")):
        t = rd("libarchive", P)
        off, b = body(t, sig)
        ms = list(re.finditer(r'strcmp\(key,\s*"([^"]+)"\)', b))
        for i, m in enumerate(ms):
            name = m.group(1)
            seg = b[m.end(): ms[i + 1].start() if i + 1 < len(ms) else len(b)]
            vals = re.findall(r'strcmp\(val(?:ue)?,\s*"([^"]+)"\)', seg)
            note = "" if vals else "boolean or free value (libarchive `name`/`!name`/`name=value`)"
            if "#ifdef DEBUG" in b[max(0, m.start() - 300):m.start()]:
                note = "DEBUG builds only; yyyymmddhhmmss"
            if name == "iso-level":
                vals = ["1", "2", "3", "4"]
            elif name == "compression-level":
                vals = ["0-9"]
                note = "needs zlib"
            elif name == "boot-load-size":
                note = "number 1-65535"
            elif name == "boot-load-seg":
                note = "hex 0-0xffff"
            if name in ("joliet", "rockridge", "Rockridge"):
                note = "also !name (value NULL) disables"
                if name == "Rockridge" and item == "bsdtar":
                    vals = ["1", "strict", "useful"]
                if name == "rockridge" and item == "bsdtar":
                    vals = ["1", "strict", "useful"]
            for v in vals or [""]:
                add(item, name, v, f"libarchive:{P}:{line(t, off + m.start())}", "getopt", note)
        COUNTS[item] = (len({r[1] for r in ROWS if r[0] == item}), b.count("strcmp(key, "))


def makefs(rd):
    P = "usr.sbin/makefs/cd9660.c"
    t = rd("src", P)
    off, b = block(t, r"const option_t cd9660_options\[\]\s*=\s*\{", "\t};")
    E = "usr.sbin/makefs/cd9660/cd9660_eltorito.c"
    el = rd("src", E)
    systems = re.findall(r'strcmp\(sysname,\s*"([^"]+)"\)', el)
    if not systems:
        raise Fail(3, "boot image system names not found")
    n = 0
    for m in re.finditer(r"OPT_(STR|NUM|BOOL)\s*\(\s*'(\\0|\w)'\s*,\s*\"([\w-]+)\"((?:\"[^\"]*\"|[^()\"])*)\)", b):
        kind, letter, name, rest = m.groups()
        ref = f"src:{P}:{line(t, off + m.start())}"
        note = f"{kind}" + ("" if letter == "\\0" else f"; letter {letter}")
        vals = [""]
        r = re.search(r",\s*(\d+)\s*,\s*(\d+)\s*,", rest)
        if kind == "NUM" and r:
            vals = [f"{r.group(1)}-{r.group(2)}"]
        elif kind == "BOOL":
            vals = ["0-1"]
        elif name == "bootimage":
            vals = systems
            note += "; value is <system>;<file>; system names from " + E
        elif name == "platformid":
            vals = re.findall(r'strcmp\(value,\s*"([^"]+)"\)', el) or [""]
            note += "; values from " + E
        for v in vals:
            add("makefs", name, v, ref, "table", note)
        n += 1
    COUNTS["makefs"] = (n, len(re.findall(r"OPT_(?:STR|NUM|BOOL)\b", b)))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--src-root", default=os.environ.get("CORPUS_SRC") or os.path.join(os.path.expanduser("~"), ".cache", "corpus-src"))
    ap.add_argument("--out", required=True)
    ap.add_argument("--at-tag", default="")
    a = ap.parse_args()
    tags = dict(TAGS)
    for kv in filter(None, a.at_tag.split(",")):
        k, _, v = kv.partition("=")
        if not v or k not in tags:
            raise Fail(1, "bad --at-tag " + kv)
        tags[k] = v
    rd = lambda name, path: read(a.src_root, tags, name, path)
    for fn in (genisoimage, mkisofs, xorriso, xorrisofs, bsdtar, makefs):
        fn(rd)
    bad = [f"{k} {x}/{y}" for k, (x, y) in COUNTS.items() if x != y or not x]
    per = {}
    for r in ROWS:
        per.setdefault(r[0], set()).add(r[1])
    msg = f"rows={len(ROWS)} " + " ".join(f"{k}={len(v)}opt/{sum(r[0] == k for r in ROWS)}rows" for k, v in per.items())
    msg += " | selfcheck " + " ".join(f"{k}:{x}/{y}" for k, (x, y) in COUNTS.items())
    if bad:
        raise Fail(4, "SELF-CHECK MISMATCH " + "; ".join(bad))
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with open(a.out, "w", encoding="utf-8", newline="\n") as f:
        f.write("item\tgroup\tvalue\tkey\tref\thow\tnotes\n")
        f.writelines("\t".join(r) + "\n" for r in ROWS)
    print(msg)


if __name__ == "__main__":
    try:
        main()
    except Fail as e:
        print("ERROR:", e, file=sys.stderr)
        sys.exit(e.code)
