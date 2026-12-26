#!/usr/bin/env python3
"""List every checksum, redundant copy and derived/duplicated value of the FAT format, one row per rule.

Run (from anywhere; CORPUS_SRC or --src-root names the source cache):
    python -I .claude/skills/corpus-fat/scripts/invariants/copies.py \
        [--src-root DIR] [--at-tag linux=v3.16,dosfstools=v2.11] --out .corpus-work/fat/lists/invariant/copies.tsv
Needs: Python 3 and git (git only when a tag is not checked out as <src-root>/<name>/<tag>; then
`git -C <a cached checkout of the source> show <tag>:<path>` is used).  --src-root defaults to $CORPUS_SRC or
~/.cache/corpus-src.

Method: RULES (below) says, for each rule, what must agree (item = structure, group = checksum | copy | derived,
value = what must agree) and its anchors: (source, path, regex, how).  Every anchor is looked up in the source text
(first line matching the regex) and the first anchor that is found gives the row's ref and how; the other anchors
that are found go into notes.  At the pinned tag a missing file or an anchor that is not found is an error.  At
another tag (--at-tag) a file or anchor that is not there gives a "not present at <tag>" note (a rule with no anchor
found at all gives one row with ref <source>:<path>:0).  REQUIRED_FROM declares from which tag a path is required;
before it a missing path is never an error.
Self-check: every found anchor is re-read a second way (whole text split on newline, line taken by index, regex
applied again) and the number of rows must equal the number of rules.
Exit status non-zero on any missing pinned file or anchor and on a self-check mismatch.
"""
import argparse, glob, os, re, subprocess, sys

PINNED = {"linux": "v7.3", "dosfstools": "v4.2", "mtools": "4.0.50", "fatgen": "1.03"}
# first tag from which a path is required (before it: "not present" note).  Tags compare by their numbers.
REQUIRED_FROM = {
    ("linux", "fs/fat/fat.h"): "v2.6.12", ("linux", "fs/fat/fatent.c"): "v2.6.12", ("linux", "fs/fat/inode.c"): "v2.6.12",
    ("linux", "fs/fat/dir.c"): "v2.6.12", ("linux", "include/uapi/linux/msdos_fs.h"): "v3.7",
    ("dosfstools", "src/lfn.c"): "v3.0.0", ("dosfstools", "src/boot.c"): "v3.0.0", ("dosfstools", "src/check.c"): "v3.0.0",
    ("dosfstools", "src/fat.c"): "v3.0.0", ("mtools", "vfat.c"): "4.0.0", ("mtools", "fat.c"): "4.0.0",
    ("mtools", "mformat.c"): "4.0.0", ("mtools", "mlabel.c"): "4.0.0", ("fatgen", "fatgen103.txt"): "1.03",
}
L, D, M, F = "linux", "dosfstools", "mtools", "fatgen"
LF = "fs/fat/"
UAPI = "include/uapi/linux/msdos_fs.h"
# (item, group, value, notes, [(source, path, regex, how)])
RULES = [
 ("LFN entry (LDIR_Chksum)", "checksum", "LDIR_Chksum = checksum of the 11 name bytes of the short entry that ends the long set (rotate right, add)",
  "one byte in every long slot; all slots of a set carry the same value",
  [(L, LF+"fat.h", r"fat_checksum\(const", "define"), (D, "src/lfn.c", r"lfn_fix_checksum\(", "define"),
   (M, "vfat.c", r"sum_shortname\(const", "define"), (F, "fatgen103.txt", r"LDIR_Chksum\t13", "table")]),
 ("LFN entry (LDIR_Chksum) across slots", "checksum", "every slot of one long set carries the same checksum, equal to the short entry's",
  "reader check: a set whose slots disagree, or disagree with the short entry, is an orphan",
  [(L, LF+"dir.c", r"fat_checksum\(\(\*de\)->name\) != alias_checksum", "grep"), (D, "src/lfn.c", r"lfn->alias_checksum == lfn_checksum", "grep"),
   (M, "vfat.c", r"v->sum != sum_shortname", "grep")]),
 ("FAT region", "copy", "FAT 2..BPB_NumFATs are copies of FAT 1 (writers mirror every FAT sector write)",
  "BPB_NumFATs usually 2; the copies hold the same entries over BPB_FATSz sectors",
  [(L, LF+"fatent.c", r"fat_mirror_bhs\(struct", "define"), (D, "src/fat.c", r"fs->nfats", "grep"),
   (M, "fat.c", r"num_fat\b", "grep"), (F, "fatgen103.txt", r"BPB_NumFATs\t16", "table")]),
 ("FAT region (BPB_ExtFlags)", "copy", "BPB_ExtFlags bit 7 clear = FATs mirrored at runtime; set = only the FAT numbered by bits 0-3 is active",
  "FAT32 only, offset 40:2; with bit 7 clear all FAT copies must agree",
  [(F, "fatgen103.txt", r"BPB_ExtFlags\t40", "table"), (L, UAPI, r"__le16\s+flags;", "grep")]),
 ("FAT32 boot sector (BPB_BkBootSec)", "copy", "sectors BkBootSec.. hold a copy of boot sector 0 (3 sectors of boot record), BPB identical",
  "BkBootSec 50:2; 0 = no backup; usually 6",
  [(D, "src/boot.c", r"check_backup_boot\(DOS_FS", "define"), (F, "fatgen103.txt", r"BPB_BkBootSec\t50", "table"),
   (L, UAPI, r"backup_boot;", "grep")]),
 ("FAT32 FSInfo (BPB_FSInfo)", "copy", "a copy of the FSInfo sector sits at the backup position; the backup BPB's BPB_FSInfo equals sector 0's; only the one at BPB_FSInfo is kept current",
  "FSInfo sector number 48:2",
  [(D, "src/boot.c", r"check_backup_boot\(DOS_FS", "define"), (F, "fatgen103.txt", r"A copy of the FSInfo sector is also there", "text"),
   (L, LF+"inode.c", r"sbi->fsinfo_sector = bpb\.fat32_info_sector", "grep")]),
 ("boot sector label (BS_VolLab)", "derived", "BS_VolLab (FAT12/16 43:11, FAT32 71:11) equals the 11-byte volume label entry (attr 0x08) of the root directory",
  "the boot-sector copy is the older; the root entry is what tools show",
  [(D, "src/check.c", r"check_boot_label\(DOS_FS", "define"), (F, "fatgen103.txt", r"This field matches the 11-byte volume label recorded in the root directory", "text"),
   (M, "mlabel.c", r"labelBlock", "grep")]),
 ("volume state (BS_Reserved1 vs FAT[1])", "derived", "boot-sector state byte bit 0 (dirty, 37:1 / 65:1) agrees with FAT[1] ClnShutBitMask (FAT16 0x8000, FAT32 0x08000000); HrdErrBitMask the next bit",
  "FAT12 has no flag bits in FAT[1]",
  [(D, "src/check.c", r"check_dirty_bits\(DOS_FS", "define"), (F, "fatgen103.txt", r"ClnShutBitMask\s+= 0x8000", "text"),
   (L, LF+"inode.c", r"sbi->dirty = bpb\.fat32_state & FAT_STATE_DIRTY", "grep")]),
 ("FAT[0] (BPB_Media)", "derived", "low 8 bits of FAT[0] equal BPB_Media (21:1); the other bits are 1",
  "FAT12 0x0FF8, FAT16 0xFFF8, FAT32 0x0FFFFFF8 for media F8",
  [(F, "fatgen103.txt", r"The first reserved cluster, FAT\[0\], contains the BPB_Media", "text"), (D, "src/fat.c", r"first_fat|media", "grep")]),
 ("FSInfo (FSI_Free_Count)", "derived", "FSI_Free_Count (488:4) equals the number of free entries (value 0) of the FAT, or 0xFFFFFFFF = unknown; at most the cluster count",
  "advisory; a mismatch is not corruption",
  [(L, LF+"inode.c", r"sbi->free_clusters = le32_to_cpu\(fsinfo->free_clusters\)", "grep"), (L, LF+"inode.c", r"sbi->free_clusters > total_clusters", "grep"),
   (D, "src/boot.c", r"fs->free_clusters = le32toh\(i\.free_clusters\)", "grep"), (F, "fatgen103.txt", r"FSI_Free_Count\t488", "table")]),
 ("FSInfo (FSI_Nxt_Free)", "derived", "FSI_Nxt_Free (492:4) is a valid cluster number (2..cluster count+1) at or before the first free cluster, or 0xFFFFFFFF = no hint",
  "advisory",
  [(L, LF+"inode.c", r"sbi->prev_free = le32_to_cpu\(fsinfo->next_cluster\)", "grep"), (L, LF+"inode.c", r"sbi->prev_free %= sbi->max_cluster", "grep"),
   (F, "fatgen103.txt", r"FSI_Nxt_Free\t492", "table")]),
 ("BPB (BPB_TotSec16 / BPB_TotSec32)", "derived", "TotSec = TotSec16 when non-zero else TotSec32; FAT32: TotSec16 = 0 and TotSec32 non-zero; FAT12/16: TotSec32 = 0 while the count is below 0x10000",
  "19:2 and 32:4",
  [(L, LF+"inode.c", r"total_sectors = bpb\.fat_sectors", "grep"), (D, "src/boot.c", r"total_sectors = sectors \? sectors", "grep"),
   (M, "mformat.c", r"set_dword\(boot->boot\.bigsect", "grep"), (F, "fatgen103.txt", r"BPB_TotSec16\t19", "table")]),
 ("BPB (BPB_FATSz16 / BPB_FATSz32)", "derived", "FAT12/16: FATSz16 non-zero; FAT32: FATSz16 = 0 and FATSz32 (36:4) non-zero; FATSz = whichever is non-zero",
  "22:2 and 36:4; the type itself comes from the cluster count, not from these",
  [(L, LF+"inode.c", r"!sbi->fat_length && bpb\.fat32_length", "grep"), (D, "src/boot.c", r"!b\.fat_length && b\.fat32_length", "grep"),
   (F, "fatgen103.txt", r"BPB_FATSz16\t22", "table")]),
 ("BPB (BPB_RootEntCnt / BPB_RootClus)", "derived", "FAT32: RootEntCnt = 0 and RootClus >= 2; FAT12/16: RootEntCnt non-zero (its sectors fill whole sectors) and no RootClus",
  "17:2 and 44:4",
  [(D, "src/boot.c", r"fs->root_cluster && fs->root_entries", "grep"), (F, "fatgen103.txt", r"BPB_RootEntCnt\t17", "table")]),
 ("BPB (FAT type)", "derived", "FAT type is fixed by CountofClusters (< 4085 FAT12, < 65525 FAT16, else FAT32) computed from TotSec, ResvdSecCnt, NumFATs x FATSz, RootDirSectors, SecPerClus; FAT32 also implies FATSz16 = 0",
  "the FATSz and RootEntCnt rows above must agree with the type this gives",
  [(F, "fatgen103.txt", r"CountofClusters = DataSec / BPB_SecPerClus", "text"), (L, LF+"inode.c", r"total_clusters = \(total_sectors - sbi->data_start\)", "grep")]),
 ("directory '.' entry", "derived", "the '.' entry's first cluster (DIR_FstClusHI:LO) equals the cluster of the directory that holds it",
  "first entry of every subdirectory; size 0; times as the directory's own entry",
  [(L, LF+"dir.c", r"fat_set_start\(&de\[0\], cluster\)", "grep"), (D, "src/check.c", r"MODIFY_START\(", "grep"), (F, "fatgen103.txt", r"for the dot entry \(the first entry\)", "text")]),
 ("directory '..' entry", "derived", "the '..' entry's first cluster equals the first cluster of the parent directory; 0 when the parent is the root, also on FAT32",
  "second entry of every subdirectory",
  [(L, LF+"dir.c", r"fat_set_start\(&de\[1\], MSDOS_I\(dir\)->i_logstart\)", "grep"), (D, "src/check.c", r'name = "\.\."', "grep"),
   (F, "fatgen103.txt", r"value is 0 if this directory is the root directory", "text")]),
]


def vkey(tag):
    return tuple(int(x) for x in re.findall(r"\d+", tag))


def read_text(src_root, name, tag, path):
    """Text of a source file at a tag, or None when the file is not there."""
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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src-root", default=os.environ.get("CORPUS_SRC") or os.path.expanduser("~/.cache/corpus-src"))
    ap.add_argument("--out", required=True)
    ap.add_argument("--at-tag", default="")
    a = ap.parse_args()
    tags = dict(PINNED)
    for kv in filter(None, a.at_tag.split(",")):
        k, v = kv.split("=", 1)
        if k not in tags:
            sys.exit(f"ERROR: unknown source in --at-tag: {k}")
        tags[k] = v
    cache, out, errors, bad, n_found = {}, [], [], [], 0
    for item, group, value, notes, anchors in RULES:
        found, missing = [], []
        for src, path, rx, how in anchors:
            tag = tags[src]
            if (src, path) not in cache:
                cache[(src, path)] = read_text(a.src_root, src, tag, path)
            text = cache[(src, path)]
            line = None
            if text is not None:
                line = next((i for i, l in enumerate(text.split("\n"), 1) if re.search(rx, l)), None)
            if line is None:
                if tag == PINNED[src]:
                    errors.append(f"{src}:{path} /{rx}/ not found at {tag}")
                else:
                    missing.append(f"not present at {src} {tag}: {path}" + ("" if text is None else f" /{rx}/"))
                continue
            # self-check, second way
            n_found += 1
            m = re.search(rx, text, re.M)
            if not m or text.count("\n", 0, m.start()) + 1 != line:
                bad.append(f"{src}:{path}:{line}")
            found.append((f"{src}:{path}:{line}", how))
        if found:
            ref, how = found[0]
            n = notes + "".join(f"; also {r} ({h})" for r, h in found[1:]) + "".join(f"; {m}" for m in missing)
        else:
            ref, how = f"{anchors[0][0]}:{anchors[0][1]}:0", anchors[0][3]
            n = notes + "".join(f"; {m}" for m in missing)
        out.append((item, group, value, f"{item}|{group}|{value}", ref, how, n))
    if errors or bad:
        sys.exit("ERROR: " + "; ".join(errors + bad))
    if len({r[3] for r in out}) != len(RULES) or len(out) != len(RULES):
        sys.exit("ERROR: self-check: row count or keys differ from the rules")
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with open(a.out, "w", encoding="utf-8", newline="\n") as f:
        f.write("item\tgroup\tvalue\tkey\tref\thow\tnotes\n")
        for r in out:
            f.write("\t".join(x.replace("\t", " ").replace("\n", " ") for x in r) + "\n")
    print(f"copies: {len(out)} rows, {n_found} anchors found; self-check ok")


main()
