#!/usr/bin/env python3
"""Write catalog/fat/locators.tsv (record-format section 5; rules.md section 5; answers.md section 4).

Run from the repository root (needs only Python 3):
    python .claude/skills/corpus-fat/scripts/make-locators.py [--lists .corpus-work/fat/lists/on-disk] [--out catalog/fat/locators.tsv] [--at-tag TAG]

Columns `structure size locator kind pointer`. One row per struct row of struct-fields.tsv (name = its `group`, as in the list), plus
the structures with no struct: fat, fat_entry, reserved_sector, root_directory_region, data_cluster. size = the struct's sizeof (empty when variable);
kind `fixed` or `field`. Locators are assigned by struct name (boot sector / FSInfo / directory entry / LFN slot); an unclassified
struct makes the script exit non-zero. --at-tag is accepted for the survey (lists are those of the pinned tags). Self-check: counts
the struct rows a second way.
"""
import argparse
import sys
from pathlib import Path

BOOT = ("sector 0 of the volume for the primary; the backup boot sector at sector BPB_BkBootSec (FAT32, usually 6)", "fixed")
FSI = ("the FSInfo sector (sector BPB_FSInfo, usually 1; FAT32); the backup copy follows the backup boot sector, at BPB_BkBootSec + 1", "field")
DE = ("the directory entry of path P (the 32-byte short entry, found by walking the path from the root; in the root directory region of FAT12/16, else in the clusters of the directory chain)", "field")
LFN = ("the LFN slot j before the directory entry of path P (the j-th 32-byte entry before the short entry, ordinals counting down)", "field")
BOOTSUB = ("a part of the boot sector: sector 0 of the volume (the backup boot sector at sector BPB_BkBootSec) at the offset of the part in the boot sector", "fixed")

CLASS = {
    "fat_boot_sector": BOOT, "dosfstools:boot_sector": BOOT, "dosfstools:boot_sector_16": BOOT,
    "dosfstools:msdos_boot_sector": BOOT, "mtools:bootsector_s": BOOT, "mtools:bootsector": BOOT,
    "mtools:oldboot_t": BOOT, "freedos-kernel:boot": BOOT, "freedos-format:STD_BS": BOOT,
    "dosfstools:msdos_volume_info": BOOTSUB, "mtools:label_blk_t": BOOTSUB, "mtools:fat32_t": BOOTSUB,
    "freedos-kernel:bpb": BOOTSUB, "freedos-format:STD_BPB": BOOTSUB, "freedos-format:FAT32_BPB": BOOTSUB,
    "freedos-format:EXT_BS": BOOTSUB,
    "fat_boot_fsinfo": FSI, "dosfstools:info_sector": FSI, "dosfstools:fat32_fsinfo": FSI, "mtools:InfoSector_t": FSI,
    "freedos-kernel:fsinfo": FSI,
    "msdos_dir_entry": DE, "dosfstools:DIR_ENT": DE, "dosfstools:msdos_dir_entry": DE, "mtools:directory": DE,
    "freedos-kernel:dirent": DE,
    "msdos_dir_slot": LFN, "freedos-kernel:lfn_entry": LFN,
}
EXTRA = [
    ("fat", "", "FAT copy K: the FATSz sectors from sector BPB_RsvdSecCnt + K * FATSz (FATSz = BPB_FATSz16, or BPB_FATSz32 if that is 0), K from 0 to BPB_NumFATs - 1", "fixed", "fatgen BPB_RsvdSecCnt, BPB_FATSz16; linux:fs/fat/inode.c:1689 fat_start"),
    ("fat_entry", "", "the FAT entry of cluster N in FAT copy K: byte offset N*2 (FAT16), N*4 (FAT32) or N + N/2 (FAT12, a 12-bit value that may straddle a sector) in FAT copy K; sector BPB_RsvdSecCnt + K*FATSz + offset / BPB_BytsPerSec", "field", "fatgen FAT entry offsets (FATOffset); linux:fs/fat/fatent.c:33 fat_ent_blocknr"),
    ("reserved_sector", "", "sector N of the reserved region (0 <= N < BPB_RsvdSecCnt): byte offset N * BPB_BytsPerSec from the volume start; sector 0 is the boot sector, sector BPB_FSInfo the FSInfo and sector BPB_BkBootSec the backup boot sector (FAT32)", "fixed", "fatgen reserved region (BPB_RsvdSecCnt); linux:fs/fat/inode.c:1568 fat_fill_super"),
    ("root_directory_region", "", "the root directory region (FAT12/16): RootDirSectors = (BPB_RootEntCnt*32 + BPB_BytsPerSec-1)/BPB_BytsPerSec sectors from sector BPB_RsvdSecCnt + BPB_NumFATs * FATSz; on FAT32 the root is the chain from cluster BPB_RootClus", "fixed", "fatgen root directory; linux:fs/fat/inode.c:1756 dir_start"),
    ("data_cluster", "", "data cluster N: sector (N - 2) * BPB_SecPerClus + FirstDataSector (FirstDataSector = BPB_RsvdSecCnt + BPB_NumFATs * FATSz + RootDirSectors); the n-th cluster of a chain by following the FAT entries from the start cluster", "field", "fatgen FirstSectorofCluster; linux:fs/fat/fat.h:252 fat_clus_to_blknr"),
]


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--lists", default=".corpus-work/fat/lists/on-disk")
    ap.add_argument("--out", default="catalog/fat/locators.tsv")
    ap.add_argument("--at-tag", default=None)
    a = ap.parse_args()
    path = Path(a.lists) / "struct-fields.tsv"
    if not path.is_file():
        sys.exit(f"missing {path}")
    lines = path.read_text(encoding="utf-8").split("\n")
    head = lines[0].split("\t")
    rows, seen, unknown = [], set(), []
    for ln in lines[1:]:
        if not ln:
            continue
        c = dict(zip(head, ln.split("\t")))
        if not c["item"].startswith(("struct ", "union ")):
            continue
        name = c["group"]
        if name in seen:
            sys.exit(f"duplicate struct {name}")
        seen.add(name)
        if name not in CLASS:
            unknown.append(name)
            continue
        size = c["value"] if c["value"].isdigit() else ""
        loc, kind = CLASS[name]
        rows.append((name, size, loc, kind, c["ref"]))
    if unknown:
        sys.exit(f"structs with no locator class: {unknown}")
    n_second = sum(1 for ln in lines if ln.startswith(("struct ", "union ")))
    if len(rows) != n_second or not rows:
        sys.exit(f"self-check failed: {len(rows)} rows vs {n_second}")
    rows += EXTRA
    with open(a.out, "w", encoding="utf-8", newline="\n") as f:
        f.write("structure\tsize\tlocator\tkind\tpointer\n")
        for r in rows:
            f.write("\t".join(r) + "\n")
    kinds = {}
    for r in rows:
        kinds[r[3]] = kinds.get(r[3], 0) + 1
    print(f"locators={len(rows)} {kinds}" + (f" at-tag={a.at_tag}" if a.at_tag else ""))


if __name__ == "__main__":
    sys.exit(main())
