#!/usr/bin/env python3
"""Write locators.tsv (structure size locator kind pointer) for the exFAT catalog.

Usage: python make-locators.py --lists <dir holding on-disk/> --out <locators.tsv>
Needs: Python 3.10+, on-disk/spec-layout.tsv and on-disk/struct-fields.tsv. Exits non-zero when a struct of either list has
no row, a row names a struct the lists lack, or a size disagrees with the lists.

Reference kinds used in `locator` (the closed list proposed for rules.md section 5):
  sector N of the volume | sector N of the device (partition tables, outside the volume) | sector N of the main/backup boot region
  | the FAT entry of cluster N in FAT K | the bit of cluster N in the allocation bitmap | data cluster N | the n-th cluster of the
  chain from cluster S | the root directory | entry j of the directory of path P | the File / Stream Extension / k-th File Name /
  k-th secondary entry of path P | the bitmap, up-case, label and GUID entries of the root | byte N of the up-case table
Sectors and clusters are numbered as in the specification: sector 0 is the boot sector, cluster 2 the first of the heap.
"""
import argparse
import csv
import sys
from pathlib import Path

SPEC = "exfat-spec:exfat-specification.md"
CL = "data cluster N = sector ClusterHeapOffset + (N-2) * 2^SectorsPerClusterShift"
UPS = "byte N of the up-case table (cluster chain from FirstCluster of the up-case entry of the root)"

# (structure, size, locator, kind, pointer source, covered struct names)
# pointer source: "G:<spec or code struct>" = ref of its first list row; "R:<region>" = ref of that VolumeStructure row
ROWS = []


def row(name, size, locator, kind, src, *covers):
    ROWS.append((name, size, locator, kind, src, covers))


for half, base in (("main", 0), ("backup", 12)):
    Half = half.capitalize()
    reg = f"of the {half} boot region (volume sector {base} + N)"
    main = half == "main"
    row(f"{half} boot sector", 512, f"sector 0 {reg}", "fixed", "G:MainBootSector" if main else "R:Backup Boot Sector",
        *(("MainBootSector", "VolumeFlags", "boot_sector", "exfatprogs:bpb64", "exfatprogs:bsx64", "exfatprogs:pbr",
           "exfat:exfat_super_block") if main else ()))
    row(f"{half} boot sector excess space", "", f"sector 0 {reg}, bytes from 512 to the sector size", "field", "G:MainBootSector")
    row(f"{half} extended boot sector", "", f"sector K {reg}, K = 1..8", "fixed",
        "G:ExtendedBootSector" if main else "R:Backup Extended Boot Sectors", *(("ExtendedBootSector",) if main else ()))
    row(f"{half} OEM parameters sector", "", f"sector 9 {reg}", "fixed",
        "G:OemParameters" if main else "R:Backup OEM Parameters", *(("OemParameters",) if main else ()))
    row(f"{half} OEM parameter", 48, f"sector 9 {reg}, byte K * 48, K = 0..9", "fixed", "G:OemParameters")
    row(f"{half} reserved sector", "", f"sector 10 {reg}", "fixed", f"R:{Half} Reserved")
    row(f"{half} boot checksum sector", "", f"sector 11 {reg}; 4-byte checksum repeated to the sector end", "fixed",
        f"R:{Half} Boot Checksum")
row("generic OEM parameters", 48, "OEM parameter K, any ParametersGuid", "field", "G:GenericParameters", "GenericParameters")
row("null OEM parameters", 48, "OEM parameter K whose ParametersGuid is the null GUID", "field", "G:NullParameters", "NullParameters")
row("flash OEM parameters", 48, "OEM parameter K whose ParametersGuid is the flash GUID", "field", "G:FlashParameters", "FlashParameters")

row("FAT alignment", "", "sector N of the volume, 24 <= N < FatOffset", "field", "R:FAT Alignment", "VolumeStructure")
row("FAT", "", "sector FatOffset + K * FatLength of the volume, FAT K", "field", "R:First FAT")
row("FAT entry", 4, "the FAT entry of cluster N in FAT K: byte N * 4 of FAT K (N = 0 and 1 are FatEntry[0] and [1])", "field",
    "G:FileAllocationTable", "FileAllocationTable")
row("FAT excess space", "", "byte (ClusterCount + 2) * 4 of FAT K to its end", "field", "G:FileAllocationTable")
row("cluster heap alignment", "", "sector N of the volume, FatOffset + FatLength * NumberOfFats <= N < ClusterHeapOffset", "field",
    "R:Cluster Heap Alignment")
row("cluster", "", f"{CL}; also the n-th cluster of the chain from cluster S", "field", "G:ClusterHeap", "ClusterHeap")
row("volume excess space", "", "sector N of the volume, from ClusterHeapOffset + ClusterCount * 2^SectorsPerClusterShift", "field",
    "R:Excess Space")
row("allocation bitmap", "", "the clusters of the chain from FirstCluster of the bitmap entry K of the root", "field",
    "G:AllocationBitmap", "AllocationBitmap")
row("allocation bitmap byte", 1, "the bit of cluster N in the allocation bitmap: byte (N-2)/8, bit (N-2)%8", "field",
    "G:AllocationBitmap")
row("up-case table", "", UPS, "field", "G:UpcaseTableDirectoryEntry")
row("up-case table entry", 2, UPS + "; stored index M at byte M * 2", "field", "G:UpcaseTableDirectoryEntry")

row("root directory", "", "the root directory: the chain from FirstClusterOfRootDirectory", "field", "G:Directory", "Directory")
row("directory", "", "the directory of path P: the clusters of its stream (chain or NoFatChain run)", "field", "G:Directory")
row("directory entry", 32, "entry j of the directory of path P (in use, deleted or end marker)", "field", "G:exfat_dentry",
    "EntryType", "exfat_dentry", "exfatprogs:exfat_dentry", "exfat:exfat_entry")
row("generic entry", 32, "entry j of the directory of path P, any type", "field", "G:GenericDirectoryEntry", "GenericDirectoryEntry")
row("generic primary entry", 32, "entry j of the directory of path P, a primary entry of any type (benign or unknown too)", "field",
    "G:GenericPrimaryDirectoryEntry", "GenericPrimaryDirectoryEntry", "GeneralPrimaryFlags")
row("generic secondary entry", 32, "the k-th secondary entry of path P", "field", "G:GenericSecondaryDirectoryEntry",
    "GenericSecondaryDirectoryEntry", "GeneralSecondaryFlags")
row("allocation bitmap entry", 32, "the bitmap entry of the root (identifier K)", "field", "G:AllocationBitmapDirectoryEntry",
    "AllocationBitmapDirectoryEntry", "BitmapFlags", "exfat:exfat_entry_bitmap")
row("up-case entry", 32, "the up-case entry of the root", "field", "G:UpcaseTableDirectoryEntry",
    "UpcaseTableDirectoryEntry", "exfat:exfat_entry_upcase")
row("volume label entry", 32, "the label entry of the root", "field", "G:VolumeLabelDirectoryEntry",
    "VolumeLabelDirectoryEntry", "exfat:exfat_entry_label")
row("volume GUID entry", 32, "the GUID entry of the root", "field", "G:VolumeGuidDirectoryEntry", "VolumeGuidDirectoryEntry")
row("GUID value", 16, "the VolumeGuid or VendorGuid field of the entry that holds it", "field", "G:Guid", "Guid",
    "exfatprogs:exfat_guid")
row("File entry", 32, "the File entry of path P", "field", "G:FileDirectoryEntry", "FileDirectoryEntry", "FileAttributes",
    "Timestamp", "UtcOffset", "exfat:exfat_entry_meta1")
row("Stream Extension entry", 32, "the Stream Extension entry of path P", "field", "G:StreamExtensionDirectoryEntry",
    "StreamExtensionDirectoryEntry", "exfat:exfat_entry_meta2")
row("File Name entry", 32, "the k-th File Name entry of path P", "field", "G:FileNameDirectoryEntry", "FileNameDirectoryEntry",
    "exfat:exfat_entry_name")
row("Vendor Extension entry", 32, "the k-th secondary entry of path P", "field", "G:VendorExtensionDirectoryEntry",
    "VendorExtensionDirectoryEntry")
row("Vendor Allocation entry", 32, "the k-th secondary entry of path P", "field", "G:VendorAllocationDirectoryEntry",
    "VendorAllocationDirectoryEntry")
row("TexFAT Padding entry", 32, "entry j of the directory of path P", "field", "G:GenericPrimaryDirectoryEntry")
row("ACL table entry", 32, "entry j of the directory of path P (type 0xA2, Linux constant only)", "field", "G:exfat_dentry")
row("ACL entry", 32, "the k-th secondary entry of path P (type 0xC2, Linux constant only)", "field", "G:exfat_dentry")
row("file data", "", "the n-th cluster of the chain from FirstCluster of the Stream Extension entry of path P (bytes to DataLength)",
    "field", "G:StreamExtensionDirectoryEntry")
row("vendor allocation data", "", "the n-th cluster of the chain from FirstCluster of the Vendor Allocation entry", "field",
    "G:VendorAllocationDirectoryEntry")

row("boot sector MBR", 390, "sector 0 of the volume, byte 120 (boot code area holding an MBR)", "fixed", "G:exfatprogs:pbr")
row("GPT header", 92, "sector 1 of the device (backup: its last sector)", "fixed", "G:exfatprogs:exfat_gpt_header",
    "exfatprogs:exfat_gpt_header")
row("GPT partition entry", 128, "sector partition_entry_lba of the device, byte K * sizeof_partition_entry", "field",
    "G:exfatprogs:exfat_gpt_entry", "exfatprogs:exfat_gpt_entry", "exfatprogs:exfat_gpt_entry_attrs")


def fail(msg):
    sys.exit(f"make-locators: {msg}")


def read(path):
    if not path.is_file():
        fail(f"missing {path}")
    with path.open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE))
    if not rows or not {"item", "group", "value", "ref"} <= set(rows[0]):
        fail(f"unexpected columns or no rows in {path}")
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--lists", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    a = ap.parse_args()
    spec = read(a.lists / "on-disk" / "spec-layout.tsv")
    code = read(a.lists / "on-disk" / "struct-fields.tsv")
    first, regions, sizes = {}, {}, {}
    for r in spec + code:
        first.setdefault(r["item"], r["ref"])
        if r["item"] == "VolumeStructure":
            regions[r["group"]] = r["ref"]
        if r["group"] == "(sizeof)":
            sizes[r["item"]] = int(r["value"].split(":")[1])
    out, covered = [], set()
    for name, size, locator, kind, src, covers in ROWS:
        how, key = src.split(":", 1)
        table = first if how == "G" else regions
        if key not in table:
            fail(f"{name}: {key!r} is not in the lists")
        for c in covers:
            if c not in first:
                fail(f"{name} covers {c!r}, which the lists lack")
            # a struct the size of the row's own structure must agree with it
            if c in sizes and size != "" and c not in ("exfatprogs:bpb64", "exfatprogs:bsx64", "exfatprogs:exfat_gpt_entry_attrs"):
                if sizes[c] != size:
                    fail(f"{name}: size {size} but {c} is {sizes[c]}")
        covered.update(covers)
        out.append((name, str(size), locator, kind, table[key]))
    missing = sorted(set(first) - covered)
    if missing:
        fail(f"structs without a row: {missing}")
    if len({o[0] for o in out}) != len(out):
        fail("duplicate structure name")
    a.out.parent.mkdir(parents=True, exist_ok=True)
    with a.out.open("w", encoding="utf-8", newline="\n") as f:
        f.write("structure\tsize\tlocator\tkind\tpointer\n")
        f.writelines("\t".join(o) + "\n" for o in out)
    kinds = [o[3] for o in out]
    print(f"locators {len(out)}: fixed {kinds.count('fixed')}, field {kinds.count('field')}; structs covered {len(covered)}/{len(first)}")


if __name__ == "__main__":
    main()
