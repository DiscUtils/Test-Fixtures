#!/usr/bin/env python3
"""ISO 9660 anchor list: mount options (lists/recipe/mount-options.tsv).
item = linux-isofs, group = `mount:<option>`, value = one accepted value or range per row, else empty (flag, or free value:
see notes). Reads linux fs/isofs/inode.c: the fs_parameter_spec table (v5.x+ new mount API) with its constant_tables, or
on older trees the match_table_t tokens. Required from linux v2.6.12.
Run: python mount_options.py --out OUT.tsv [--src-root DIR] [--at-tag linux=TAG]
Needs: Python 3.8+. Source tree <src-root>/linux/<tag>, else `git -C <src-root>/linux show <tag>:<path>`.
Exit: 0 ok, 1 usage, 2 missing input, 3 parse failure, 4 self-check mismatch.
Self-check: spec table: distinct Opt_* in the table vs Opt_* of the enum minus Opt_err; token table: entries parsed vs
`{Opt_` lines counted in the table.
"""
import argparse, os, re, subprocess, sys

PATH = "fs/isofs/inode.c"


def die(code, msg):
    print("ERROR:", msg, file=sys.stderr)
    sys.exit(code)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--src-root", default=os.environ.get("CORPUS_SRC") or os.path.join(os.path.expanduser("~"), ".cache", "corpus-src"))
    ap.add_argument("--out", required=True)
    ap.add_argument("--at-tag", default="")
    a = ap.parse_args()
    tag = "v7.3"
    if a.at_tag:
        k, _, v = a.at_tag.partition("=")
        if k != "linux" or not v:
            die(1, "bad --at-tag " + a.at_tag)
        tag = v
    p = os.path.join(a.src_root, "linux", tag, PATH)
    if os.path.isfile(p):
        with open(p, encoding="utf-8", errors="replace") as f:
            t = f.read()
    else:
        try:
            g = os.path.join(a.src_root, "linux", tag)
            if not os.path.isdir(os.path.join(g, ".git")):
                g = os.path.join(a.src_root, "linux")
            t = subprocess.check_output(["git", "-C", g, "show", f"{tag}:{PATH}"],
                                        encoding="utf-8", errors="replace")
        except (subprocess.CalledProcessError, OSError):
            die(2, f"missing input linux:{PATH} at {tag}")
    t = re.sub(r"/\*.*?\*/", lambda m: re.sub(r"[^\n]", " ", m.group(0)), t, flags=re.S)
    line = lambda pos: t.count("\n", 0, pos) + 1
    rows, seen = [], set()

    def add(name, value, pos, notes):
        key = f"linux-isofs|mount:{name}|{value}"
        if key not in seen:
            seen.add(key)
            rows.append(["linux-isofs", f"mount:{name}", value, key, f"linux:{PATH}:{line(pos)}", "table", notes])

    # ranges enforced by the parsing code, not by the table
    ranges = {"session": (["0-98"], "u32; n >= 99 rejected"), "block": (["512", "1024", "2048"], "u32; others rejected")}
    spec = re.search(r"fs_parameter_spec\s+isofs_param_spec\[\]\s*=\s*\{(.*?)\n\};", t, re.S)
    if spec:
        ents = list(re.finditer(r'fsparam_(\w+)\s*\(\s*"(\w+)"\s*,\s*(Opt_\w+)\s*(?:,\s*(\w+))?\)', spec.group(1)))
        for m in ents:
            kind, name, opt, tbl = m.groups()
            pos = spec.start(1) + m.start()
            note = f"{opt}; fsparam_{kind}"
            vals = [""]
            if tbl:
                c = re.search(r"constant_table\s+%s\[\]\s*=\s*\{(.*?)\n\};" % tbl, t, re.S)
                if not c:
                    die(3, "constant table not found: " + tbl)
                vals = re.findall(r'\{\s*"(\w+)"', c.group(1))
                note += "; " + tbl
            elif name in ranges:
                vals, note = ranges[name][0], f"{opt}; {ranges[name][1]}"
            if opt == "Opt_ignore":
                note += "; accepted and ignored"
            for v in vals:
                add(name, v, pos, note)
        em = re.search(r"enum\s*\{([^}]*Opt_[^}]*)\}", t)
        if not em:
            die(3, "no Opt_ enum")
        got, want = {m.group(3) for m in ents}, set(re.findall(r"Opt_\w+", em.group(1))) - {"Opt_err"}
        x, y = len(got), len(want)
    else:
        tm = re.search(r"match_table_t\s+tokens\s*=\s*\{(.*?)\n\};", t, re.S)
        if not tm:
            die(3, "no fs_parameter_spec and no tokens table")
        x = 0
        for m in re.finditer(r'\{\s*(Opt_\w+)\s*,\s*"([^"]*)"\s*\}', tm.group(1)):
            opt, pat = m.groups()
            name, _, v = pat.partition("=")
            kind = ""
            if v.startswith("%"):
                kind, v = v, ""
            vals = ranges[name][0] if name in ranges else [v]
            for val in vals:
                add(name, val, tm.start(1) + m.start(), f"{opt}; token '{pat}'")
            x += 1
        y = len(re.findall(r"\{\s*Opt_(?!err)", tm.group(1)))
    if x != y or not rows:
        die(4, f"SELF-CHECK MISMATCH {x}/{y}")
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with open(a.out, "w", encoding="utf-8", newline="\n") as f:
        f.write("item\tgroup\tvalue\tkey\tref\thow\tnotes\n")
        f.writelines("\t".join(r) + "\n" for r in rows)
    print(f"tag={tag} rows={len(rows)} options={len({r[1] for r in rows})} selfcheck {x}/{y}")


if __name__ == "__main__":
    main()
