#!/usr/bin/env python3
"""exFAT constants, enums, bad-character sets and timestamp bit fields of the open implementations.

Run: ~/.venvs/corpus/Scripts/python.exe -I constants.py --out <constants.tsv> [--src-root DIR] [--at-tag NAME=TAG,..]
Needs: python libclang (evaluates the macros), struct_fields.py beside this file (source reading).
Columns: item, group (other trees prefixed "<tree>:"), value, key, ref, how, notes (defining expression).
Header files listed with ALL take every #define (minus guards, byte-order wrappers and field aliases); the other
files take the listed names only. Self-check: names found by the #define parser against a plain line scan.
"""
import argparse, os, re, sys
from pathlib import Path
import clang.cindex as ci
sys.path.insert(0, str(Path(__file__).resolve().parent))
from struct_fields import Sources, die, clean, INTS, HEADER

ALL = None
# (tree, path, names or ALL, REQUIRED_FROM)
INPUTS = [
    ("linux", "fs/exfat/exfat_raw.h", ALL, "v5.7"),
    ("linux", "fs/exfat/exfat_fs.h", "ES_IDX_FILE ES_IDX_STREAM ES_IDX_FIRST_FILENAME EXFAT_FILENAME_ENTRY_NUM "
     "ES_IDX_LAST_FILENAME ES_ENTRY_NUM ES_MAX_ENTRY_NUM MAX_NAME_LENGTH MAX_CHARSET_SIZE FAT_ENT_SIZE "
     "CLUSTER_TO_BITMAP_ENT BITMAP_ENT_TO_CLUSTER EXFAT_MIN_SUBDIR", "v5.7"),
    ("linux", "fs/exfat/nls.c", "EXFAT_NUM_UPCASE UTBL_COUNT", "v5.7"),
    ("linux", "fs/exfat/misc.c", "TIMEZONE_SEC SECS_PER_MIN", "v5.7"),
    ("exfatprogs", "include/exfat_ondisk.h", ALL, "1.0.1"),
    ("exfatprogs", "include/libexfat.h", "KB MB EXFAT_MIN_NUM_SEC_VOL EXFAT_MAX_NUM_SEC_VOL EXFAT_MAX_NUM_CLUSTER "
     "DEFAULT_BOUNDARY_ALIGNMENT DEFAULT_SECTOR_SIZE EXFAT_UPCASE_TABLE_CHARS EXFAT_UPCASE_TABLE_SIZE "
     "EXFAT_MAX_SECTOR_SIZE EXFAT_MAX_HASH_COUNT EXFAT_MAX_UPCASE_CHARS EXFAT_MAX_UPCASE_TABLE_SIZE "
     "EXFAT_MBR_PART_TYPE EXFAT_GPT_PART_TYPE BOOT_SEC_IDX EXBOOT_SEC_IDX EXBOOT_SEC_NUM OEM_SEC_IDX "
     "RESERVED_SEC_IDX CHECKSUM_SEC_IDX BACKUP_BOOT_SEC_IDX EXFAT_DUMMY_BOOTCODE_SIZE EXFAT_MAX_BOOTCODE_MSGLEN "
     "EXFAT_BOOTCODE_MSG_JMP_OFFSET", "1.4.5"),
    ("exfatprogs", "include/exfat_fs.h", "EXFAT_NAME_MAX", "1.4.5"),
    ("exfatprogs", "include/upcase_table.h", "EXFAT_UPCASE_TABLE_CHKSUM", "1.4.5"),
    ("exfatprogs", "mkfs/mkfs.h", "MIN_NUM_SECTOR EXFAT_MAX_CLUSTER_SIZE EXFAT_HEAD_ZERO_OUT EXFAT_GPT_ENTRY_SIZE "
     "EXFAT_GPT_ENTRY_CNT EXFAT_GPT_ENTRY_ARR_SIZE EXFAT_GPT_MIN_PART_ALIGNMENT", "1.4.5"),
    ("exfatprogs", "dump/dump.c", "EXFAT_MIN_SECT_SIZE_BITS EXFAT_MAX_SECT_SIZE_BITS", "1.4.5"),
    ("exfat", "libexfat/exfatfs.h", ALL, "v1.0.0"),
    ("exfat", "libexfat/exfat.h", "EXFAT_NAME_MAX", "v1.0.0"),
]
# group by name, first match wins
GROUPS = [
    ("timestamp", r"TZ|TIMEZONE|TIMESTAMP|SECS_PER"),
    ("checksum modes", r"^CS_|CHKSUM|CHECKSUM_SEC"),
    ("attribute bits", r"ATTR"),
    ("stream flags", r"ALLOC_(POSSIBLE|FAT|NO)|_SF_|EXFAT_FLAG_"),
    ("volume flags", r"^VOL_|VOLUME_DIRTY|MEDIA_FAILURE|STATE_MOUNTED"),
    ("limits", r"MAX_NUM_CLUSTER"),
    ("FAT entry values", r"_CLUSTER$|CLUSTER_(FREE|BAD|END)|FREE_CLUSTER|FIRST_(DATA_)?CLUSTER|LAST_DATA|RESERVED_CLUSTERS|FAT_ENT_SIZE|BITMAP_ENT|CLUSTER_32"),
    ("upcase", r"UPCASE_(TABLE|CHARS)|UTBL|NUM_UPCASE|MAX_UPCASE|UPCASE_CHARS"),
    ("entry types", r"^EXFAT_(UNUSED|DELETE|INVAL|LAST|SEC|BITMAP|UPCASE|VOLUME|FILE|GUID|PADDING|ACLTAB|STREAM|NAME|ACL|VENDOR_EXT|VENDOR_ALLOC)$|IS_EXFAT|^EXFAT_ENTRY_|MSDOS_"),
    ("limits", r"MAX|MIN|_LEN$|ENTRIES|DENTR|ES_|FILENAME_ENTRY|COUNT"),
    ("boot sector", r"SIGNATURE|STR_EXFAT|BOOT|_SEC_(IDX|NUM)$|SECTOR|PART_TYPE|^PBR"),
    ("other", r""),
]
SKIP = re.compile(r"^_.*_H_?$|_H_INCLUDED$|^cpu_to_|^le\d+_to_cpu$|^(BOOTSEC_)$")
DEF = re.compile(r"^[ \t]*#[ \t]*define[ \t]+(\w+)(\([^)]*\))?((?:.*\\\n)*.*)$", re.M)
STUB = INTS + """#define UINT16_MAX 65535
#define cpu_to_le16(x) (x)
#define cpu_to_le32(x) (x)
#define MB_LEN_MAX 16
"""


def nocomment(text):
    return re.sub(r"/\*.*?\*/|//[^\n]*", lambda m: "\n" * m.group().count("\n"), text, flags=re.S)


def lineof(text, pos):
    return text.count("\n", 0, pos) + 1


def definitions(text):
    """name -> (params, body, line, kind); the last definition in a file wins (the little-endian #else arm)."""
    t = nocomment(text)
    out = {}
    for m in DEF.finditer(t):
        body = " ".join(m.group(3).replace("\\\n", " ").split())
        out[m.group(1)] = (m.group(2) or "", body, lineof(t, m.start(1)), "define")
    enums = []
    for m in re.finditer(r"\benum\s*\w*\s*\{([^{}]*)\}\s*;", clean(text)):
        enums.append(m.group())
        for e in re.finditer(r"([A-Za-z_]\w*)\s*(?:=[^,]*)?(?:,|$)", m.group(1).strip()):
            pos = clean(text).find(e.group(1), m.start())
            out.setdefault(e.group(1), ("", "enum", lineof(clean(text), pos), "enum"))
    return out, enums


def evaluate(defs, enums, names):
    """Integer value of each name, by compiling enumerators with libclang; None if not a constant."""
    src = [STUB]
    for n, (p, body, _, kind) in defs.items():
        if kind == "define" and body and not SKIP.search(n) and not n.startswith("cpu_"):
            src.append(f"#ifndef {n}\n#define {n}{p} {body}\n#endif")
    src += enums
    head = "\n".join(src) + "\n"
    first = head.count("\n") + 1
    head += "".join(f"enum E{i} : long long {{ v{i} = (long long)({n}) }};\n" for i, n in enumerate(names))
    tu = ci.Index.create().parse("/virtual_eval/e.cpp", args=["-std=c++17", "--target=x86_64-linux-gnu", "-nostdinc"],
                                 unsaved_files=[("/virtual_eval/e.cpp", head)])
    bad = {d.location.line - first for d in tu.diagnostics if d.severity >= 3}
    res = {}
    for c in tu.cursor.get_children():
        if c.kind == ci.CursorKind.ENUM_DECL and re.fullmatch(r"E\d+", c.spelling):
            i = int(c.spelling[1:])
            if i not in bad and "<< 64" not in defs.get(names[i], ("", ""))[1]:
                for k in c.get_children():
                    res[names[i]] = k.enum_value
    return res


def fmt(v, body):
    if v < 0:
        return str(v)
    return f"0x{v:X}" if re.search(r"0x|<<|~", body) else str(v)


def table_rows(src):
    """Values that live in code, not in macros: bad characters and the date/time bit fields."""
    rows = []

    def need(tree, path, req):
        t = src.read(tree, path)
        if t is None and src.required(tree, req):
            die(f"{tree}:{path} missing at {src.tags[tree]}")
        return None if t is None else nocomment(t)

    def block(tree, path, rx, req):
        t = need(tree, path, req)
        m = t and re.search(rx, t, re.S)
        if not m:
            if src.required(tree, req):
                die(f"{tree}:{path}: table {rx} not found")
            rows.append((path, ("" if tree == "linux" else tree + ":") + "bad-character sets", "", f"{tree}:{path}:0",
                         "table", "not present at " + src.tags[tree]))
        return t, m

    def chars(tree, path, item, rx, pat, req, extra=None):
        pre = "" if tree == "linux" else tree + ":"
        t, m = block(tree, path, rx, req)
        if not m:
            return
        hits = list(re.finditer(pat, m.group(1)))
        for h in hits:
            tok = h.group(1)
            if tok.startswith("'"):
                c = tok[1:-1][-1]
                v = f"0x{ord(c):04X}"
            elif "..." in tok:
                v = "-".join(f"0x{int(x, 16):04X}" for x in tok.split("..."))
            else:
                v = f"0x{int(tok, 16):04X}"
            rows.append((item, pre + "bad-character sets", v, f"{tree}:{path}:{lineof(t, m.start(1) + h.start())}", "table", tok))
        if not hits:
            die(f"{tree}:{path}: empty table {item}")
        if extra:
            e = re.search(extra, m.group(1))
            if not e:
                die(f"{tree}:{path}: {item} control rule not found")
            rows.append((item, pre + "bad-character sets", e.group(), f"{tree}:{path}:{lineof(t, m.start(1) + e.start())}", "table", "range rule"))

    chars("linux", "fs/exfat/nls.c", "bad_uni_chars", r"bad_uni_chars\[\]\s*=\s*\{(.*?)\}", r"(0x[0-9A-Fa-f]{4})", "v5.7")
    chars("exfatprogs", "include/libexfat.h", "exfat_bad_char", r"bool exfat_bad_char\([^)]*\)\s*\{(.*?)\n\}",
          r"case (0x[0-9A-Fa-f]+):", "1.4.5", r"w < 0x[0-9A-Fa-f]+")
    chars("exfat", "libexfat/lookup.c", "is_allowed", r"bool is_allowed\([^)]*\)\s*\{(.*?)\n\}",
          r"case (0x\w+ \.\.\. 0x\w+|'\\?.'):", "v1.3.0")

    def bits(tree, path, req, entries):
        t = need(tree, path, req)
        pre = "" if tree == "linux" else tree + ":"
        for item, value, rx in entries:
            m = t and re.search(rx, t)
            if not m:
                if src.required(tree, req):
                    die(f"{tree}:{path}: {item} expression not found")
                rows.append((item, pre + "timestamp", "", f"{tree}:{path}:0", "text", "not present at " + src.tags[tree]))
                continue
            rows.append((item, pre + "timestamp", value, f"{tree}:{path}:{lineof(t, m.start())}", "text",
                         " ".join(m.group().split())))

    bits("linux", "fs/exfat/misc.c", "v7.3", [
        ("date.year", "bits 9-15, +1980", r"1980 \+ \(d >> 9\)"),
        ("date.month", "bits 5-8", r"d >> 5 & 0x000F"),
        ("date.day", "bits 0-4", r"d & 0x001F"),
        ("time.hour", "bits 11-15", r"t >> 11"),
        ("time.minute", "bits 5-10", r"\(t >> 5\) & 0x003F"),
        ("time.double_second", "bits 0-4, x2", r"\(t & 0x001F\) << 1"),
        ("tz.offset", "bits 0-6, signed, 15 minute units; 0x40-0x7F negative", r"0x40 <= \(tz_off[^\n]*|if \(tz_off <= 0x3F\)"),
    ])
    bits("exfat", "libexfat/time.c", "v1.4.0", [
        ("date.year", "bits 9-15, +1980", r"ndate >> 9"),
        ("date.month", "bits 5-8", r"ndate >> 5 & 0xf"),
        ("date.day", "bits 0-4", r"ndate & 0x1f"),
        ("time.hour", "bits 11-15", r"ntime >> 11"),
        ("time.minute", "bits 5-10", r"ntime >> 5 & 0x3f"),
        ("time.double_second", "bits 0-4, x2", r"ntime & 0x1f"),
    ])
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src-root", default=os.environ.get("CORPUS_SRC", str(Path.home() / ".cache/corpus-src")))
    ap.add_argument("--out", required=True)
    ap.add_argument("--at-tag")
    a = ap.parse_args()
    src = Sources(a.src_root, a.at_tag)
    files, trees = [], {}
    for tree, path, names, req in INPUTS:
        text = src.read(tree, path)
        if text is None:
            if src.required(tree, req):
                die(f"{tree}:{path} missing at {src.tags[tree]}")
            files.append((tree, path, names, req, None, {}))
            continue
        defs, enums = definitions(text)
        files.append((tree, path, names, req, text, defs))
        d, e = trees.setdefault(tree, ({}, []))
        for k, v in defs.items():
            d.setdefault(k, v)
        e.extend(enums)
    rows, found, scanned = [], 0, 0
    for tree, path, names, req, text, defs in files:
        pre = "" if tree == "linux" else tree + ":"
        if text is None:
            rows.append((path, pre + "other", "", f"{tree}:{path}:0", "define", "not present at " + src.tags[tree]))
            continue
        if names is ALL:
            sel = [n for n, (p, body, _, _) in defs.items() if not SKIP.search(n) and not body.startswith("dentry.") and body]
            plain = set(re.findall(r"^[ \t]*#[ \t]*define[ \t]+(\w+)(?:\([^)]*\))?[ \t]+(?!dentry\.)\S", nocomment(text), re.M))
            plain = {n for n in plain if not SKIP.search(n)}
            sdefs = {n for n in sel if defs[n][3] == "define"}
            if plain != sdefs:
                die(f"self-check {tree}:{path}: parser {len(sdefs)} names, line scan {len(plain)}: {sorted(plain ^ sdefs)[:6]}")
        else:
            sel = [n for n in names.split() if n in defs]
            missing = [n for n in names.split() if n not in defs]
            if missing and src.tags[tree] == {"linux": "v7.3", "exfatprogs": "1.4.5", "exfat": "v1.4.0"}[tree]:
                die(f"{tree}:{path}: names missing {missing}")
            rows += [(n, pre + "other", "", f"{tree}:{path}:0", "define", "not present at " + src.tags[tree]) for n in missing]
            lines = nocomment(text)
            plain = [n for n in sel if re.search(rf"^[ \t]*(#[ \t]*define[ \t]+)?{n}\b", lines, re.M)]
            if len(plain) != len(sel):
                die(f"self-check {tree}:{path}: parser {len(sel)}, line scan {len(plain)}")
        found += len(sel)
        scanned += len(sel)
        d, e = trees[tree]
        merged = dict(d)
        merged.update(defs)
        vals = evaluate(merged, e, [n for n in sel if not defs[n][0]])
        for n in sel:
            params, body, line, how = defs[n]
            if n in vals:
                value = fmt(vals[n], body)
                note = body if body != value else ""
            else:
                value = body
                note = f"function-like {params}" if params else "not an integer constant"
            group = next(g for g, rx in GROUPS if re.search(rx, n))
            rows.append((n, pre + group, value, f"{tree}:{path}:{line}", how, note))
    rows += table_rows(src)
    lines, keys, per = [HEADER], set(), {}
    for item, group, value, ref, how, note in rows:
        value, note = value.replace("\t", " "), note.replace("\t", " ")
        key = f"{item}|{group}|{value}"
        if key in keys:
            die("duplicate key " + key)
        keys.add(key)
        per[group.split(":")[-1]] = per.get(group.split(":")[-1], 0) + 1
        lines.append("\t".join((item, group, value, key, ref, how, note)))
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines) + "\n", "utf-8", newline="\n")
    print(f"rows {len(rows)}; names {found} = line scan {scanned}; per group {per}")


if __name__ == "__main__":
    main()
