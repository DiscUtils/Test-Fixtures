#!/usr/bin/env python3
"""Recipe list of the partition tools: options, sfdisk script headers/fields, parted commands/flags, pdisk commands.

Run:  python tool_options.py --src-root ~/.cache/corpus-src --out tool-options.tsv [--at-tag NAME=TAG,...]
Needs: Python 3 only. Exits non-zero on a missing input, an empty group or a second-count mismatch.
"""
import argparse
import pathlib
import re
import sys

TAGS = {"util-linux": "v2.42.4", "gptfdisk": "1.0.10", "parted": "v3.8", "pdisk": "pdisk-10"}
rows, checks = [], []


def die(msg):
    sys.exit("tool_options: " + msg)


class Src:
    def __init__(self, root, tags, source, path):
        p = pathlib.Path(root) / source / tags[source] / path
        if not p.is_file():
            die(f"missing {p}")
        self.source, self.path = source, path
        self.text = p.read_text(encoding="utf-8", errors="replace")
        self.lines = self.text.splitlines()

    def ref(self, n):
        return f"{self.source}:{self.path}:{n}"

    def find(self, pat, start=1):
        for n in range(start, len(self.lines) + 1):
            if re.search(pat, self.lines[n - 1]):
                return n
        die(f"{self.path}: no line matches {pat!r}")

    def block(self, pat, end_pat, start=1):
        a = self.find(pat, start)
        b = self.find(end_pat, a + 1)
        return [(n, self.lines[n - 1]) for n in range(a, b + 1)]


def add(item, group, value, ref, how, notes=""):
    rows.append((item, group, value, f"{item}|{group}|{value}", ref, how, " ".join(notes.split())))


def check(name, first, second):
    checks.append((name, first, second))


SF_NOTES = {
    "--sector-size": "512, 1024, 2048 or 4096 only; else the device's",
    "--partno": "partition number from 1", "--wipe": "modes of wipemode_from_string: auto, always, never",
    "--wipe-partitions": "modes of wipemode_from_string: auto, always, never",
    "--unit": "deprecated; only S accepted", "--move-data": "requires -N; optional typescript file",
    "--lock": "optional mode, 1 when given without value", "--color": "optional mode, auto when given without value",
    "--label": "table type of the new table", "--label-nested": "nested table type", "--verify": "may be combined with --list",
    "--id": "deprecated, acts as --part-type", "--change-id": "deprecated, acts as --part-type",
    "--print-id": "deprecated, acts as --part-type", "--Linux": "deprecated, ignored",
    "--show-pt-geometry": "deprecated, acts as --show-geometry", "--force": "", "--json": "implies --dump",
}


def sfdisk(s):
    body = s.block(r"static const struct option longopts\[\]", r"\{ NULL, 0, NULL, 0 \}")
    short = re.search(r'getopt_long\(argc, argv, "([^"]+)"', s.text).group(1)
    short_line = s.find(r'getopt_long\(argc, argv, "')
    letters, n_long = set(), 0
    for n, line in body:
        m = re.search(r'\{\s*"([^"]+)",\s*(\w+_argument),\s*NULL,\s*(\'(.)\'|\w+)', line)
        if not m:
            continue
        n_long += 1
        name, arg, val, ch = "--" + m[1], m[2], m[3], m[4]
        note = SF_NOTES.get(name, "")
        add("sfdisk", "option", name, s.ref(n), "getopt", "; ".join(x for x in (arg, f"short -{ch}" if ch else "", note) if x))
        if ch and ch in short:
            letters.add(ch)
            add("sfdisk", "option", "-" + ch, s.ref(n), "getopt", f"alias of {name}" + (f"; {note}" if note else ""))
    for ch in short.replace(":", ""):
        if ch not in letters:
            n = s.find(rf"case '{ch}':", short_line)
            add("sfdisk", "option", "-" + ch, s.ref(n), "getopt", "short only")
            letters.add(ch)
    check("sfdisk long", n_long, sum(1 for _, l in body if re.search(r"_argument", l)))
    check("sfdisk short", len(letters), len(set(short.replace(":", ""))))


HDR_NOTES = {
    "label": "unknown label name is an error; forces the label", "unit": "only 'sectors'",
    "sector-size": "must be a multiple of 512; sizes recalculated when it differs from the device",
    "table-length": "GPT number of entries", "grain": "written only when not 1 MiB",
    "device": "informative", "label-id": "disk identifier",
}
FIELD_NOTES = {
    "start": "sectors, or bytes with a suffix; default or + = next free / move down", "size": "sectors or suffixed; + = maximum",
    "bootable": "flag without value", "Id": "old spelling of type", "type": "code, GUID, shortcut, alias or name",
    "name": "hex escapes decoded", "uuid": "partition UUID", "attrs": "GPT attributes string",
}


def script(s):
    body = s.block(r"static int parse_line_header", r"^\tif \(!s")
    text = "\n".join(l for _, l in body)
    names = re.findall(r'"([^"]+)"', text[text.index("supported[]"):text.index("};")])
    for name in names:
        n = next(n for n, l in body if f'"{name}"' in l)
        add("sfdisk", "header", name, s.ref(n), "table", HDR_NOTES.get(name, ""))
    written = set(re.findall(r'fdisk_script_set_header\(dp, "([^"]+)"', s.text))
    check("script headers", len(names), len(set(names) | written))
    a, b = s.find(r"static int parse_line_nameval"), s.find(r"static int parse_line_valcommas")
    fields = []
    for n in range(a, b):
        for m in re.finditer(r'c_strncasecmp\(p, "(\w+)=?", \d+\)', s.lines[n - 1]):
            fields.append(m[1])
            add("sfdisk", "field", m[1], s.ref(n), "table", FIELD_NOTES.get(m[1], ""))
    check("script fields", len(fields), "\n".join(s.lines[a - 1:b - 1]).count("c_strncasecmp("))
    enum = s.find(r"enum \{ ITEM_START", b)
    for pos, m in enumerate(re.findall(r"ITEM_(\w+)", s.lines[enum - 1]), 1):
        add("sfdisk", "comma-field", m.lower(), s.ref(enum), "table", f"position {pos} of the comma form")


def sgdisk(s, man):
    body = s.block(r"struct poptOption theOptions\[\]", r"POPT_AUTOHELP")
    longs = []
    notes = {"--set-alignment": "default 2048 sectors (gpt.h:19); max 65536 (gpt.h:20)",
             "--resize-table": "default table 128 entries (support.h:66)",
             "--new": "0 = default start/end; +/- relative values"}
    for n, line in body:
        m = re.search(r"\{\"([\w-]+)\",\s*'(.)',\s*(POPT_ARG_\w+)", line)
        if not m:
            continue
        tail = "".join(l for k, l in body if n <= k <= n + 1)
        d = re.findall(r'"((?:[^"\\]|\\.)*)"', tail)
        desc, syntax = d[1], d[2] if len(d) > 2 else ""
        name, ch = "--" + m[1], "-" + m[2]
        longs.append(m[1])
        note = "; ".join(x for x in (desc, syntax, notes.get(name, "")) if x)
        add("sgdisk", "option", name, s.ref(n), "table", note)
        add("sgdisk", "option", ch, s.ref(n), "table", f"alias of {name}")
    auto = body[-1][0]
    for v in ("--help", "-?", "--usage"):
        add("sgdisk", "option", v, s.ref(auto), "table", "POPT_AUTOHELP")
    documented = {x.replace("\\", "") for x in re.findall(r"^\.B .*?\\-\\-([A-Za-z\\-]+)", man.text, re.M)}
    # --resize-table is in the popt table but not in sgdisk.8 (1.0.10)
    check("sgdisk options vs man page", sorted(set(longs) | {"help", "usage"}), sorted(documented | {"resize-table"}))


def parted(s, disk, hdr):
    body = s.block(r"static struct option const options\[\]", r"\{NULL,\s+0, NULL, 0\}")
    short = re.search(r'"(hlmjsfva:)"', s.text)
    if not short:
        die("parted short option string changed")
    helps = dict(re.findall(r'\{"([\w-]+)",\s+N_\("([^"]+)"\)\}', s.text))
    count, letters = 0, 0
    for n, line in body:
        m = re.search(r'\{"([\w-]+)",\s+(\w+),\s+NULL,\s+(\'(.)\'|\w+)\}', line)
        if not m:
            continue
        count += 1
        name, ch = "--" + m[1], m[4]
        note = helps.get(m[1], "hidden, for tests" if "pretend" in m[1] else "")
        if ch == "a":
            note = "none, cylinder, minimal or optimal; default optimal (parted.c:155)"
        add("parted", "option", name, s.ref(n), "getopt", note)
        if ch:
            letters += 1
            add("parted", "option", "-" + ch, s.ref(n), "getopt", f"alias of {name}")
    check("parted long", count, sum(1 for _, l in body if re.match(r'\s*\{"', l)))
    check("parted short", letters, len(short[1].replace(":", "")))
    start = s.find(r"^_init_commands")
    end = s.find(r"^_done_commands")
    region = "\n".join(s.lines[start - 1:end])
    cmds = 0
    for m in re.finditer(r'str_list_create_unique \("([\w-]+)"((?:, _\("[\w-]+"\))?)((?:, "[\w-]+", _\("[\w-]+"\))*)', region):
        n = start + region[:m.start()].count("\n")
        aliases = re.findall(r'(?<!_\()"([\w-]+)"', m[3])
        cmds += 1
        notes = {"resize": "removed in parted 3.0"}.get(m[1], "")
        add("parted", "command", m[1], s.ref(n), "table", notes)
        for al in aliases:
            add("parted", "command", al, s.ref(n), "table", f"alias of {m[1]}")
    check("parted commands", cmds, len(re.findall(r"\bcommand_create \(", region)))
    for group, fn, enum_pat, prefix in (("partition-flag", "ped_partition_flag_get_name", r"PED_PARTITION_", "PED_PARTITION_"),
                                        ("disk-flag", "ped_disk_flag_get_name", r"PED_DISK_", "PED_DISK_")):
        a = disk.find("^" + fn)
        b = disk.find(r"^}", a)
        seg = "\n".join(disk.lines[a - 1:b])
        found = re.findall(r'case (' + prefix + r'\w+):\s*return N_\("([\w-]+)"\)', seg)
        for const, name in found:
            add("parted", group, name, disk.ref(disk.find(rf"case {const}:", a)), "table", const)
        # second count: the enumerators in the public header
        tag = "_PedPartitionFlag" if group == "partition-flag" else "_PedDiskFlag"
        a = hdr.find(r"^enum " + tag)
        block = "\n".join(hdr.lines[a - 1:hdr.find(r"^\}", a)])
        enum = set(re.findall(r"^\s*(" + prefix + r"\w+)", block, re.M))
        check("parted " + group, sorted(c for c, _ in found), sorted(enum))


def pdisk(s):
    body = s.block(r"static struct option long_options\[\]", r"\{0, 0, 0, 0\}")
    short = re.search(r'getopt_long\(argc, argv, "(\w+)"', s.text)[1]
    sl = s.find(r'getopt_long\(argc, argv, "')
    n_long, seen = 0, set()
    notes = {"--list": "optional device argument", "--readonly": "toggles; off by default",
             "--debug": "off by default; unlocks a, p, c, x commands", "--logical": "toggles physical/logical"}
    for n, line in body:
        m = re.search(r'\{"(\w+)",\s*(\w+),\s*0,\s*(\'(.)\'|\w+)\}', line)
        if not m:
            continue
        n_long += 1
        name, ch = "--" + m[1], m[4]
        add("pdisk", "option", name, s.ref(n), "getopt", notes.get(name, m[2]))
        if ch:
            seen.add(ch)
            add("pdisk", "option", "-" + ch, s.ref(n), "getopt", f"alias of {name}")
    for ch in short:
        if ch not in seen:
            add("pdisk", "option", "-" + ch, s.ref(s.find(rf"case '{ch}':", sl)), "getopt",
                "short form of --logical" if ch == "L" else "short only")
            seen.add(ch)
    check("pdisk long", n_long, sum(1 for _, l in body if "_argument," in l))
    check("pdisk short", len(seen), len(short))
    levels = (("command-top", r"^interact\(\)", r"^get_options", "print_top_notes"),
              ("command-edit", r"^edit\(char \*name", r"^do_update_dpme", ""),
              ("command-expert", r"^do_expert\(", r"^do_change_map_size", ""))
    for group, a_pat, b_pat, _ in levels:
        a = s.find(a_pat)
        b = s.find(b_pat, a)
        helps, letters, pending = {}, [], []
        for n in range(a, b):
            h = re.search(r'printf\("  (\w)    (.*?)\\n"\)', s.lines[n - 1])
            if h:
                helps[h[1]] = h[2][1:-1] if h[2].startswith("(") and h[2].endswith(")") else h[2]
        for n in range(a, b):
            m = re.match(r"\s*case '(.)':", s.lines[n - 1])
            if m:
                pending.append((m[1], n))
                continue
            if pending:
                text = next((helps[c] for c, _ in reversed(pending) if c in helps), "")
                for c, ln in pending:
                    letters.append(c)
                    same = [x for x, _ in pending if x != c]
                    note = "print help" if c == "?" else helps.get(c, text)
                    if same:
                        note += f"; same as {' '.join(same)}"
                    add("pdisk", group, c, s.ref(ln), "table", note)
                pending = []
        missing = sorted(set(helps) - set(letters))
        check(f"pdisk {group} help letters without a case", missing, [])
        check(f"pdisk {group} cases", len(letters), len(re.findall(r"case '.':", "\n".join(s.lines[a - 1:b - 1]))))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src-root", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--at-tag", default="")
    a = ap.parse_args()
    tags = dict(TAGS)
    for pair in filter(None, a.at_tag.split(",")):
        k, v = pair.split("=", 1)
        if k not in tags:
            die(f"unknown source {k}")
        tags[k] = v
    src = lambda source, path: Src(a.src_root, tags, source, path)
    sfdisk(src("util-linux", "disk-utils/sfdisk.c"))
    script(src("util-linux", "libfdisk/src/script.c"))
    sgdisk(src("gptfdisk", "gptcl.cc"), src("gptfdisk", "sgdisk.8"))
    parted(src("parted", "parted/parted.c"), src("parted", "libparted/disk.c"), src("parted", "include/parted/disk.in.h"))
    pdisk(src("pdisk", "pdisk.c"))
    bad = [c for c in checks if c[1] != c[2]]
    for name, x, y in bad:
        if isinstance(x, list):
            x, y = sorted(set(x) - set(y)), sorted(set(y) - set(x))
        print(f"MISMATCH {name}: {x} vs {y}", file=sys.stderr)
    if len({r[3] for r in rows}) != len(rows):
        die("duplicate keys")
    if bad:
        die(f"{len(bad)} self-check mismatches")
    out = pathlib.Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8", newline="\n") as f:
        f.write("item\tgroup\tvalue\tkey\tref\thow\tnotes\n")
        f.writelines("\t".join(r) + "\n" for r in rows)
    counts = {}
    for r in rows:
        counts[f"{r[0]}/{r[1]}"] = counts.get(f"{r[0]}/{r[1]}", 0) + 1
    print(f"{len(rows)} rows, {len(checks)} checks ok; " + ", ".join(f"{k}={v}" for k, v in counts.items()))


if __name__ == "__main__":
    main()
