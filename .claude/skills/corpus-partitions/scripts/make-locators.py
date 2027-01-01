#!/usr/bin/env python3
"""Write locators.tsv for the partitions catalog (columns: structure size locator kind pointer).

Run:  python make-locators.py --lists <lists dir> --out <dir>
Needs: <lists dir>/on-disk/struct-fields.tsv. Python 3 only, no source cache.
The rows are fixed below; the lists are used to check that every on-disk struct has a locator row.
Exits non-zero on a missing list, an unmapped struct or a mapping to a row that does not exist.
S = logical sector size, B = the map block size in the driver descriptor record (sbBlkSize).
Sizes are empty where they vary: GPT header (the rest of the sector), GPT entry (SizeOfPartitionEntry),
entry arrays, free space.
"""
import argparse
import sys
from pathlib import Path

EFI = "efi-spec:efi-1.10.txt:"
MS = "ms-disks:how-basic-disks-work.txt:"
IM = "inside-macintosh-devices:scsi-manager.txt:"

ROWS = [
    ("MBR", "512", "LBA 0 (byte 0); also the protective and hybrid MBR", "fixed", EFI + "17114"),
    ("MBR entry", "16", "byte 446 + 16 * (N - 1) of the MBR, N from 1 to 4", "fixed", "linux:include/linux/msdos_partition.h:7"),
    ("EBR", "512", "K-th EBR, K from 1: the first at start_sect * S of the extended entry of the MBR; each next at "
     "(that start_sect + start_sect of entry 2 of the EBR before) * S", "field", MS + "613"),
    ("EBR entry", "16", "byte 446 + 16 * (N - 1) of the K-th EBR, N from 1", "field", MS + "613"),
    ("primary GPT header", "", "LBA 1 (byte S)", "fixed", EFI + "16885"),
    ("backup GPT header", "", "AlternateLBA of the primary GPT header * S (in a sound disk the last LBA)", "field", EFI + "16885"),
    ("primary GPT entry array", "", "PartitionEntryLBA of the primary GPT header * S; "
     "NumberOfPartitionEntries * SizeOfPartitionEntry bytes", "field", EFI + "16986"),
    ("backup GPT entry array", "", "PartitionEntryLBA of the backup GPT header * S; "
     "NumberOfPartitionEntries * SizeOfPartitionEntry bytes", "field", EFI + "16986"),
    ("primary GPT entry", "", "PartitionEntryLBA * S + SizeOfPartitionEntry * (N - 1), both of the primary GPT header, "
     "N from 1", "field", EFI + "16986"),
    ("backup GPT entry", "", "PartitionEntryLBA * S + SizeOfPartitionEntry * (N - 1), both of the backup GPT header, "
     "N from 1", "field", EFI + "16986"),
    ("driver descriptor record", "512", "byte 0 (block 0)", "fixed", IM + "1179"),
    ("partition map entry", "512", "byte N * B, N from 1", "field", IM + "1251"),
    ("free space", "", "LBA n * S, a sector in no table structure and no partition extent (also a disk's last LBA and "
     "stray bytes)", "field", EFI + "16885"),
]

# on-disk struct (any source's name for it) -> the row that locates it
STRUCTS = {
    "MBR": ["legacy_mbr", "gpt_legacy_mbr", "MASTER_BOOT_RECORD", "disk_blk0"],
    "MBR entry": ["msdos_partition", "gpt_mbr_record", "dos_partition", "gpt_record", "MBR_PARTITION_RECORD", "fdisk_part"],
    "primary GPT header": ["gpt_header", "EFI_PARTITION_TABLE_HEADER", "gpt_hdr"],
    "primary GPT entry": ["gpt_entry", "gpt_entry_attributes", "gpt_guid", "gpt_uuid", "EFI_PARTITION_ENTRY", "gpt_ent"],
    "driver descriptor record": ["mac_driver_desc", "Block0", "DDMap", "apm_ddr"],
    "partition map entry": ["mac_partition", "DPME", "dpme", "apm_ent"],
}


def fail(msg):
    sys.exit("make-locators: " + msg)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--lists", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    src = Path(a.lists) / "on-disk" / "struct-fields.tsv"
    if not src.is_file():
        fail(f"no {src}")
    lines = [l.split("\t") for l in src.read_text(encoding="utf-8").splitlines()[1:] if l.strip()]
    structs = {l[0].rsplit(":", 1)[-1] for l in lines}
    names = [r[0] for r in ROWS]
    mapped = {s: row for row, ss in STRUCTS.items() for s in ss}
    if not structs:
        fail("empty struct list")
    if structs - set(mapped):
        fail("structs with no locator row: " + ", ".join(sorted(structs - set(mapped))))
    if set(STRUCTS) - set(names) or len(names) != len(set(names)):
        fail("bad or duplicate row name")
    out = Path(a.out) / "locators.tsv"
    out.parent.mkdir(parents=True, exist_ok=True)
    text = "".join("\t".join(r) + "\n" for r in [("structure", "size", "locator", "kind", "pointer"), *ROWS])
    out.write_text(text, encoding="utf-8", newline="\n")
    # self-check: count a second way, from the file as written
    back = out.read_text(encoding="utf-8").splitlines()[1:]
    if len(back) != len(ROWS) or any(len(l.split("\t")) != 5 for l in back):
        fail("written file does not match the rows")
    fixed = sum(1 for l in back if l.split("\t")[3] == "fixed")
    print(f"locators {len(back)} (fixed {fixed}, field {len(back) - fixed}); structs covered {len(structs)}")


if __name__ == "__main__":
    main()
