#!/usr/bin/env python3
"""List every reserved, unused or must-be-zero field group of the FAT on-disk structures, one row per group.

Run (from anywhere; CORPUS_SRC or --src-root names the source cache):
    python -I .claude/skills/corpus-fat/scripts/invariants/reserved.py \
        [--src-root DIR] [--lists-dir .corpus-work/fat/lists/on-disk] [--at-tag linux=v3.16,dosfstools=v2.11] \
        --out .corpus-work/fat/lists/invariant/reserved.tsv
Needs: Python 3 and git (git only when a tag is not checked out as <src-root>/<name>/<tag>).  The lists-dir holds
struct-fields.tsv and spec-layout.tsv (made by the on-disk extractors).

Method: (1) rows of struct-fields.tsv and spec-layout.tsv whose field name (last dotted part of item) is reserved-like
(NAME_RX) become rows, value = OFFSET:SIZE of the list row; fields that only hold a count or a name of a
reserved-sector count (COUNT_NOT_RESERVED) are listed in EXCLUDED with the reason and not written.  (2) EXTRAS are
groups that no field name carries: LDIR_FstClusLO (must be 0), the NTRes bits other than the case bits, the top 4 bits
of a FAT32 entry; each is anchored in the source text (regex must be found at the pinned tag, else error; at another
tag a missing file or regex gives a "not present at <tag>" note).  REQUIRED_FROM names the tag from which an extras
file is required.
Self-check: the struct-fields.tsv is re-read with a plain line splitter (no csv helper); every struct that has a field
named reserved-like must have a row in the output or all of its reserved-like fields must be in EXCLUDED.  Exit
status non-zero on a missing input, an unfound pinned anchor, or a self-check failure.
"""
import argparse, glob, os, re, subprocess, sys

PINNED = {"linux": "v7.3", "dosfstools": "v4.2", "mtools": "4.0.50", "fatgen": "1.03", "kernel": "ke2046"}
REQUIRED_FROM = {("linux", "fs/fat/fatent.c"): "v2.6.12", ("linux", "include/uapi/linux/msdos_fs.h"): "v3.7",
                 ("dosfstools", "src/fat.c"): "v3.0.0", ("mtools", "fat.c"): "4.0.0", ("fatgen", "fatgen103.txt"): "1.03"}
NAME_RX = re.compile(r"reserved|rsvd|unused|res_2m|^lcase$", re.I)
# (list item) -> reason: reserved-like name that is not a reserved field
EXCLUDED = {
    "fat_boot_sector.reserved": "count of reserved sectors (BPB_RsvdSecCnt), not a must-be-zero field",
    "boot_sector.reserved": "count of reserved sectors (BPB_RsvdSecCnt)",
    "boot_sector_16.reserved": "count of reserved sectors (BPB_RsvdSecCnt)",
    "msdos_boot_sector.reserved": "count of reserved sectors (BPB_RsvdSecCnt)",
    "bpb.bpb_nreserved": "count of reserved sectors", "boot.bt_bpb.bpb_nreserved": "count of reserved sectors",
    "STD_BPB.reserved_sectors": "count of reserved sectors",
    "BPB_RsvdSecCnt": "count of reserved sectors",
    "msdos_dir_entry.start": "first-cluster field of a short entry, used",
    "dosfstools:msdos_dir_entry.start": "first-cluster field of a short entry, used",
}
# `start` is only reserved in a long slot: keep it only where the struct is a slot
START_OK = re.compile(r"slot|lfn", re.I)

# (item, group, value, notes, source, path, regex, how)
EXTRAS = [
 ("msdos_dir_slot.start (LDIR_FstClusLO)", "must-be-zero", "26:2", "long-slot first-cluster field; must be 0 (fatgen: 'Must be ZERO ... meaningless in a long dir entry')",
  [("linux", "include/uapi/linux/msdos_fs.h", r"__le16\s+start;\s*/\* starting cluster number, 0 in long slots", "grep"),
   ("fatgen", "fatgen103.txt", r"LDIR_FstClusLO\t26", "table")]),
 ("msdos_dir_entry.lcase (DIR_NTRes) bits other than the case bits", "reserved-bits", "12:1",
  "bit 3 (0x08, CASE_LOWER_BASE) and bit 4 (0x10, CASE_LOWER_EXT) carry the Linux/NT lower-case flags; the other bits (mask 0xE7) are reserved; fatgen: DIR_NTRes reserved for Windows NT, write 0",
  [("linux", "include/uapi/linux/msdos_fs.h", r"#define CASE_LOWER_BASE", "define"),
   ("fatgen", "fatgen103.txt", r"DIR_NTRes\t12", "table")]),
 ("FAT32 entry (top 4 bits)", "reserved-bits", "3:1",
  "a FAT32 entry is 32 bits but only the low 28 are the cluster value (mask 0x0FFFFFFF); the top 4 bits (high nibble of byte 3 of the entry) are reserved, preserved on write, ignored on read",
  [("linux", "fs/fat/fatent.c", r"ent32_p\) & 0x0fffffff", "grep"), ("mtools", "fat.c", r"define FAT32_ADDR 0x0fffffff", "define"),
   ("dosfstools", "src/fat.c", r"0x0*FFFFFFF|0xfffffff", "grep")]),
]


def vkey(tag):
    return tuple(int(x) for x in re.findall(r"\d+", tag))


def read_text(src_root, name, tag, path):
    p = os.path.join(src_root, name, tag, path)
    if os.path.isfile(p):
        with open(p, encoding="utf-8", errors="replace", newline="") as f:
            return f.read()
    for co in sorted(glob.glob(os.path.join(src_root, name, "*"))):
        if os.path.isdir(os.path.join(co, ".git")):
            r = subprocess.run(["git", "-C", co, "show", f"{tag}:{path}"], capture_output=True)
            if r.returncode == 0:
                return r.stdout.decode("utf-8", "replace")
    return None


def read_list(path):
    if not os.path.isfile(path):
        sys.exit(f"ERROR: input list missing: {path}")
    with open(path, encoding="utf-8", newline="") as f:
        lines = f.read().split("\n")
    if not lines[0].startswith("item\tgroup\tvalue"):
        sys.exit(f"ERROR: unexpected header in {path}")
    return [l.split("\t") for l in lines[1:] if l.strip()]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src-root", default=os.environ.get("CORPUS_SRC") or os.path.expanduser("~/.cache/corpus-src"))
    ap.add_argument("--lists-dir", default=".corpus-work/fat/lists/on-disk")
    ap.add_argument("--out", required=True)
    ap.add_argument("--at-tag", default="")
    a = ap.parse_args()
    tags = dict(PINNED)
    for kv in filter(None, a.at_tag.split(",")):
        k, v = kv.split("=", 1)
        if k not in tags:
            sys.exit(f"ERROR: unknown source in --at-tag: {k}")
        tags[k] = v
    out, seen = [], set()
    sf = read_list(os.path.join(a.lists_dir, "struct-fields.tsv"))
    sl = read_list(os.path.join(a.lists_dir, "spec-layout.tsv"))
    for rows in (sf, sl):
        for r in rows:
            item, group, value, key, ref, how = r[:6]
            notes = r[6] if len(r) > 6 else ""
            name = item.split(".")[-1]
            if not NAME_RX.search(name):
                continue
            if item in EXCLUDED or name in EXCLUDED:
                continue
            if not re.fullmatch(r"\d+:\d+", value):
                continue
            k = f"{item}|{group}|{value}"
            if k in seen:
                continue
            seen.add(k)
            extra = ""
            if item == "fat_boot_fsinfo.reserved2":
                extra = "; linux covers 496:16 (reserved2[4]), fatgen FSI_Reserved2 is 496:12 and FSI_TrailSig 508:4 lies inside the linux array"
            kind = "reserved-bits" if name in ("lcase",) else "reserved"
            out.append((item, group, value, k, ref, how,
                        (f"{kind} / unused / must-be-zero field; list row: " + notes + extra) +
                        ("; DIR_NTRes: bits 3 and 4 are the case bits, the rest reserved" if name == "lcase" else "")))
    n_list = len(out)
    errors = []
    for item, group, value, notes, anchors in EXTRAS:
        found, missing = [], []
        for src, path, rx, how in anchors:
            tag = tags[src]
            text = read_text(a.src_root, src, tag, path)
            line = None
            if text is not None:
                line = next((i for i, l in enumerate(text.split("\n"), 1) if re.search(rx, l)), None)
            if line is None:
                if tag == PINNED[src]:
                    errors.append(f"{src}:{path} /{rx}/ not found at {tag}")
                else:
                    missing.append(f"not present at {src} {tag}: {path}")
            else:
                m = re.search(rx, text, re.M)
                if not m or text.count("\n", 0, m.start()) + 1 != line:
                    errors.append(f"self-check {src}:{path}:{line}")
                found.append((f"{src}:{path}:{line}", how))
        if found:
            ref, how = found[0]
            n = notes + "".join(f"; also {r} ({h})" for r, h in found[1:]) + "".join(f"; {x}" for x in missing)
        else:
            ref, how, n = f"{anchors[0][0]}:{anchors[0][1]}:0", anchors[0][3], notes + "".join(f"; {x}" for x in missing)
        out.append((item, group, value, f"{item}|{group}|{value}", ref, how, n))
    if errors:
        sys.exit("ERROR: " + "; ".join(errors))
    # self-check: plain re-read of struct-fields.tsv; every struct with a reserved-like field must be covered
    with open(os.path.join(a.lists_dir, "struct-fields.tsv"), encoding="utf-8", newline="") as f:
        raw = [l.split("\t") for l in f.read().split("\n")[1:] if l.strip()]
    covered = {r[0] for r in out}
    structs, miss = {}, []
    for c in raw:
        nm = c[0].split(".")[-1]
        if re.search(r"reserved|rsvd|unused", nm, re.I) and re.fullmatch(r"\d+:\d+", c[2]):
            structs.setdefault(c[1], []).append(c[0])
    for st, items in structs.items():
        for it in items:
            if it not in covered and it not in EXCLUDED:
                miss.append(f"{st}:{it}")
    if miss:
        sys.exit("ERROR: self-check: reserved-like fields not in the output: " + ", ".join(miss))
    keys = [r[3] for r in out]
    if len(set(keys)) != len(keys):
        sys.exit("ERROR: duplicate keys")
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with open(a.out, "w", encoding="utf-8", newline="\n") as f:
        f.write("item\tgroup\tvalue\tkey\tref\thow\tnotes\n")
        for r in out:
            f.write("\t".join(x.replace("\t", " ").replace("\n", " ") for x in r) + "\n")
    print(f"reserved: {len(out)} rows ({n_list} from lists, {len(EXTRAS)} extras); {len(structs)} structs self-checked ok")


main()
