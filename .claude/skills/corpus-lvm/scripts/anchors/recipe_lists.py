#!/usr/bin/env python3
"""Recipe lists for lvm: build vocabulary.
Run: python -I scripts/recipe_lists.py SRC_ROOT REPO_ROOT [--list commands|config|dm-table|tpt|vdo|all]
SRC_ROOT = corpus source cache (has lvm2/v2_03_44, linux/v7.3, thin-provisioning-tools/v1.3.5, vdo/8.3.2.1).
Writes REPO_ROOT/.corpus-work/lvm/lists/recipe/{lvm-commands,lvm-config,dm-table,tpt-options,vdo-options}.tsv
Columns: item group value key ref how notes. Self-check counts entries a second way; exit 1 on mismatch/missing file.
"""
import re, sys
from pathlib import Path

LV, LX, TP, VD = "lvm2/v2_03_44", "linux/v7.3", "thin-provisioning-tools/v1.3.5", "vdo/8.3.2.1"
SRC = None


def fail(m):
    print("ERROR: " + m, file=sys.stderr)
    sys.exit(1)


def rd(rel):
    p = SRC / rel
    if not p.is_file():
        fail(f"missing {p}")
    return p.read_text(encoding="utf-8", errors="replace")


def cl(s):
    return re.sub(r"\s+", " ", str(s)).strip()


def lineno(text, pos):
    return text.count("\n", 0, pos) + 1


class L:
    def __init__(s):
        s.rows = {}

    def add(s, item, group, value, ref, how, notes=""):
        item, group, value = cl(item), cl(group), cl(value)
        k = f"{item}|{group}|{value}"
        if k not in s.rows:
            s.rows[k] = (item, group, value, k, ref, how, cl(notes)[:300])

    def write(s, root, name):
        d = root / ".corpus-work/lvm/lists/recipe"
        d.mkdir(parents=True, exist_ok=True)
        with open(d / name, "w", encoding="utf-8", newline="\n") as f:
            f.write("item\tgroup\tvalue\tkey\tref\thow\tnotes\n")
            for r in s.rows.values():
                f.write("\t".join(r) + "\n")
        return len(s.rows)


def split_args(s):
    out, depth, cur, q, i = [], 0, "", None, 0
    while i < len(s):
        c = s[i]
        if q:
            cur += c
            if c == "\\":
                cur += s[i + 1]
                i += 1
            elif c == q:
                q = None
        elif c in "\"'":
            q = c
            cur += c
        elif c == "(":
            depth += 1
            cur += c
        elif c == ")":
            depth -= 1
            cur += c
        elif c == "," and depth == 0:
            out.append(cur.strip())
            cur = ""
        else:
            cur += c
        i += 1
    out.append(cur.strip())
    return out


def macro_body(text, start):
    depth, q, i = 0, None, start
    while i < len(text):
        c = text[i]
        if q:
            if c == "\\":
                i += 1
            elif c == q:
                q = None
        elif c in "\"'":
            q = c
        elif c == "(":
            depth += 1
        elif c == ")":
            depth -= 1
            if depth == 0:
                return text[start + 1:i], i
        i += 1
    fail("unbalanced macro")


OPT = re.compile(r"(--[a-z0-9-]+)(?:\s+([A-Za-z][A-Za-z0-9_|]*))?")


def do_commands(root):
    out = L()
    ah = rd(f"{LV}/tools/args.h")
    n_args = 0
    for m in re.finditer(r"^arg\(", ah, re.M):
        body, _ = macro_body(ah, m.end() - 1)
        a = split_args(body)
        if a[0] == "ARG_UNUSED":
            continue
        n_args += 1
        out.add("(args.h)", "--" + a[2].strip('"'), a[3], f"lvm2:tools/args.h:{lineno(ah, m.start())}", "text",
                f"id {a[0]}; short {a[1]}")
    chk = len(re.findall(r"^arg\(", ah, re.M)) - 1
    if n_args != chk:
        fail(f"args.h count {n_args} != {chk}")
    cf = rd(f"{LV}/tools/command-lines.in")
    logical = []
    for n, ln in enumerate(cf.split("\n"), 1):
        s = ln.rstrip()
        if not s.strip() or s.lstrip().startswith("#"):
            logical.append((n, ""))
            continue
        if re.match(r"^[A-Z][A-Z_0-9]*:", s) or re.match(r"^[a-z]", s) or not logical or not logical[-1][1]:
            logical.append((n, s))
        else:
            ln0, t = logical[-1]
            logical[-1] = (ln0, t + " " + s.strip())
    groups = {}

    def parse_opts(t):
        r = []
        for tok in [x.strip() for x in t.split(",")]:
            if re.match(r"^OO_\w+$", tok):
                r += groups.get(tok, [])
                continue
            for m in OPT.finditer(tok):
                r.append((m.group(1), m.group(2) or ""))
        return r

    for n, t in logical:
        m = re.match(r"^(OO_\w+):\s*(.*)$", t)
        if m:
            groups[m.group(1)] = parse_opts(m.group(2))
    cmds = []
    cur = None
    for n, t in logical:
        if not t:
            continue
        if re.match(r"^[a-z]", t):
            cur = {"name": t.split()[0], "line": n, "id": "",
                   "opts": [(m.group(1), m.group(2) or "") for m in OPT.finditer(t)]}
            cmds.append(cur)
        elif cur and re.match(r"^(OO|IO):", t):
            cur["opts"] += parse_opts(t.split(":", 1)[1])
        elif cur and t.startswith("ID:"):
            cur["id"] = t[3:].strip()
    for c in cmds:
        for g, v in c["opts"] + groups.get("OO_ALL", []):
            out.add(c["name"], g, v, f"lvm2:tools/command-lines.in:{c['line']}", "text", f"command-line id {c['id']}")
    names = {c["name"] for c in cmds}
    names2 = {m.group(1) for m in re.finditer(r"^([a-z]\w*)\s", cf, re.M)}
    if names != names2:
        fail(f"command names differ {names ^ names2}")
    n = out.write(root, "lvm-commands.tsv")
    return f"lvm-commands {n} rows; {n_args} args.h entries ({chk} counted), {len(cmds)} command lines, {len(names)} commands"


def do_config(root):
    t = rd(f"{LV}/lib/config/config_settings.h")
    out = L()
    secs = {}
    ents = []
    for m in re.finditer(r"^(cfg_section|cfg_array_runtime|cfg_runtime|cfg_array|cfg)\(", t, re.M):
        body, _ = macro_body(t, m.end() - 1)
        a = split_args(body)
        k = m.group(1)
        ln = lineno(t, m.start())
        if k == "cfg_section":
            secs[a[0]] = (a[2], a[1].strip('"'), a[4], ln)
        else:
            if k.endswith("runtime"):
                dflt, vs = "(runtime)", a[5]
            else:
                dflt, vs = a[5], a[6]
            ents.append((a[1].strip('"'), a[2], dflt, vs, a[3], a[4], ln, k))

    def path(sid):
        if sid == "root_CFG_SECTION":
            return ""
        p, nm, _, _ = secs[sid]
        pp = path(p)
        return (pp + "/" if pp else "") + nm

    for sid, v in secs.items():
        if sid == "root_CFG_SECTION":
            continue
        out.add(path(v[0]) or "(root)", v[1] + "/", "(section)", f"lvm2:lib/config/config_settings.h:{v[3]}", "text",
                "since " + re.sub(r"\s", "", v[2]))
    for nm, par, d, vs, fl, ty, ln, k in ents:
        out.add(path(par), nm, d, f"lvm2:lib/config/config_settings.h:{ln}", "text",
                f"since {re.sub(r'[ ]', '', vs)}; {ty}; {k}; flags {cl(fl)}")
    chk = len(re.findall(r"^cfg\w*\(", t, re.M))
    got = len(ents) + len(secs)
    if got != chk:
        fail(f"config count {got} != {chk}")
    n = out.write(root, "lvm-config.tsv")
    return f"lvm-config {n} rows; {len(ents)} settings + {len(secs) - 1} sections ({chk} counted)"


def do_dm(root):
    out = L()
    files = ["dm-linear.c", "dm-stripe.c", "dm-zero.c", "dm-thin.c", "dm-cache-target.c", "dm-writecache.c",
             "dm-integrity.c", "dm-raid.c", "dm-raid1.c", "dm-log.c", "dm-log-userspace-base.c", "dm-snap.c",
             "dm-exception-store.c", "dm-snap-persistent.c", "dm-snap-transient.c", "dm-vdo/dm-vdo-target.c",
             "dm-table.c"]
    ntg = 0
    pat = re.compile(r"(?:strcasecmp|strcmp|sysfs_streq|strncmp|strncasecmp)\s*\(\s*[\w>.\-\[\]]+\s*,\s*\"([\w:+\-]+)\"")
    for f in files:
        p = SRC / LX / "drivers/md" / f
        if not p.is_file():
            fail(f"missing {p}")
        t = p.read_text(encoding="utf-8", errors="replace")
        ref = f"linux:drivers/md/{f}"
        tg = [(m.group(1), lineno(t, m.start())) for m in re.finditer(r"\.name\s*=\s*\"([\w-]+)\"", t)]
        base = tg[0][0] if tg else Path(f).stem
        for nm, ln in tg:
            out.add(nm, "(target)", "", f"{ref}:{ln}", "text", "target_type name")
            ntg += 1
        for m in pat.finditer(t):
            out.add(base if f != "dm-table.c" else "(dm-table)", m.group(1), "", f"{ref}:{lineno(t, m.start())}",
                    "text", "keyword compared in ctr/arg parsing")
        for m in re.finditer(r"\{\s*(\d+)\s*,\s*(\d+)\s*,\s*\"([^\"]{3,100})\"\s*\}", t):
            out.add(base, m.group(3), f"{m.group(1)}..{m.group(2)}", f"{ref}:{lineno(t, m.start())}", "text",
                    "dm_arg range")
    dd = SRC / LX / "Documentation/admin-guide/device-mapper"
    if not dd.is_dir():
        fail(f"missing {dd}")
    npar = 0
    for p in sorted(dd.glob("*.rst")):
        for n, ln in enumerate(p.read_text(encoding="utf-8", errors="replace").split("\n"), 1):
            m2 = re.match(r"^\s{2,}([a-z][\w-]*)\s+(<.*)$", ln)
            if m2:
                for par in re.findall(r"<[^>]+>|\[[^\]]+\]", m2.group(2)):
                    out.add(m2.group(1), par, "", f"linux:Documentation/admin-guide/device-mapper/{p.name}:{n}",
                            "text", "doc table line")
                    npar += 1
    k = out.write(root, "dm-table.tsv")
    return f"dm-table {k} rows; {ntg} target names, {npar} doc params"


def do_tpt(root):
    out = L()
    d = SRC / TP / "src/commands"
    if not d.is_dir():
        fail(f"missing {d}")
    tot = 0
    cnt2 = 0
    for p in sorted(d.glob("*.rs")):
        if p.stem == "mod":
            continue
        t = p.read_text(encoding="utf-8")
        tool = p.stem if p.stem != "engine" else "(engine)"
        cnt2 += len(re.findall(r"\.long\(\"", t))
        starts = [m.start() for m in re.finditer(r"Arg::new\(", t)] + [len(t)]
        for a, b in zip(starts, starts[1:]):
            c = t[a:b]
            nm = re.match(r"Arg::new\(\"([^\"]+)\"", c).group(1)
            lg = re.search(r"\.long\(\"([^\"]+)\"", c)
            sh = re.search(r"\.short\('(.)'", c)
            vn = re.search(r"\.value_name\(\"([^\"]+)\"", c)
            ref = f"thin-provisioning-tools:src/commands/{p.name}:{lineno(t, a)}"
            if lg:
                out.add(tool, "--" + lg.group(1), vn.group(1) if vn else "", ref, "text",
                        f"arg {nm}" + (f"; short -{sh.group(1)}" if sh else ""))
                tot += 1
            elif sh:
                out.add(tool, "-" + sh.group(1), "", ref, "text", f"arg {nm}")
            else:
                out.add(tool, "<" + nm + ">", "", ref, "text", "positional/other arg")
        for m in re.finditer(r"Command::new\(\"([\w_-]+)\"", t):
            out.add(tool, "(command)", m.group(1),
                    f"thin-provisioning-tools:src/commands/{p.name}:{lineno(t, m.start())}", "text", "clap command")
    if tot != cnt2:
        fail(f"tpt long options {tot} != counted {cnt2}")
    k = out.write(root, "tpt-options.tsv")
    return f"tpt-options {k} rows; {tot} long option args ({cnt2} .long( counted)"


def do_vdo(root):
    out = L()
    d = SRC / VD / "utils/vdo"
    tot = 0
    n_tbl = 0
    tblre = re.compile(r"struct option\s+\w+\[\]\s*=\s*\{(.*?)\};", re.S)
    for p in sorted(d.glob("*.c")):
        t = p.read_text(encoding="utf-8", errors="replace")
        m = tblre.search(t)
        if not m:
            continue
        n_tbl += len(re.findall(r"\{\s*\"[\w-]+\"\s*,", m.group(1)))
        base = lineno(t, m.start())
        for nm, arg, sh in re.findall(r"\{\s*\"([\w-]+)\"\s*,\s*(\w+)\s*,\s*\w+\s*,\s*([^}]*?)\s*\}", m.group(1)):
            out.add(p.stem, "--" + nm, arg, f"vdo:utils/vdo/{p.name}:{base}", "text", f"short {sh}")
            tot += 1
    for p in sorted((d / "man").glob("*.8")):
        t = p.read_text(encoding="utf-8", errors="replace")
        for n, ln in enumerate(t.split("\n"), 1):
            m = re.match(r"^\.B\s+(\\-\\-[\w\\-]+)", ln)
            if m:
                out.add(p.stem, m.group(1).replace("\\", ""), "", f"vdo:utils/vdo/man/{p.name}:{n}", "text",
                        "man page option")
    ad = d / "adaptlvm"
    if ad.is_file():
        t = ad.read_text(encoding="utf-8", errors="replace")
        for m in re.finditer(r"(--[a-z][\w-]+)", t):
            out.add("adaptlvm", m.group(1), "", f"vdo:utils/vdo/adaptlvm:{lineno(t, m.start())}", "text",
                    "script option")
    if n_tbl != tot:
        fail(f"vdo option rows {tot} != {n_tbl}")
    k = out.write(root, "vdo-options.tsv")
    return f"vdo-options {k} rows; {tot} getopt entries ({n_tbl} counted)"


def main():
    global SRC
    a = []
    sel = "all"
    argv = sys.argv[1:]
    i = 0
    while i < len(argv):
        if argv[i] == "--list":
            sel = argv[i + 1]
            i += 2
        else:
            a.append(argv[i])
            i += 1
    if len(a) != 2:
        fail("usage: recipe_lists.py SRC_ROOT REPO_ROOT [--list X]")
    SRC = Path(a[0])
    root = Path(a[1])
    fns = {"commands": do_commands, "config": do_config, "dm-table": do_dm, "tpt": do_tpt, "vdo": do_vdo}
    if sel != "all" and sel not in fns:
        fail("unknown list " + sel)
    for k, f in fns.items():
        if sel in ("all", k):
            print(f(root))


main()
