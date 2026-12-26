#!/usr/bin/env python3
"""Write catalog/udf/locators.tsv (rules.md section 5).

Usage: python make-locators.py [--lists .corpus-work/udf/lists/on-disk] [--out catalog/udf/locators.tsv]
Columns `structure size locator kind pointer`. One row per structure an edit reaches (struct names of fs/udf/ecma_167.h and
osta_udf.h; `size` is the struct size from struct-fields.tsv where it is fixed, else empty). `kind` is one of: fixed (a sector
the geometry gives), vds (descriptor of a tag identifier in the main or reserve volume descriptor sequence), field-block (named
by a field of another structure), file-offset (allocation descriptors or data of a file), in-structure (bytes inside another
structure), path (file entry, FID or attribute by path). The pointer is the struct's first row in struct-fields.tsv (linux,
else udftools, else netbsd), else the first spec-layout row. Exits non-zero on a duplicate row or an empty pointer.
"""
import argparse
import csv
import sys
from pathlib import Path

ANCH = "the sector 256 of the volume (also N-256, N-1 and 512)"
VDS = "the descriptor with tag identifier {t} at position i of the main (or reserve) volume descriptor sequence"
VRS = "the sector at byte 32768 + k * max(block size, 2048) of the volume (k-th volume structure descriptor)"
FE = "the file entry of path P (the ICB the FID of P points to; the root from the FSD)"
AD = "the allocation descriptors of path P: in the ICB after l_ea bytes of the extended attribute space, or in an allocation extent descriptor n of path P"
SP = "the sparing table i (locSparingTable[i] of the sparable partition map)"
MD = "the metadata file, metadata mirror file or metadata bitmap file entry (metadataFileLoc, metadataMirrorFileLoc, metadataBitmapFileLoc of the metadata partition map)"


def IN(x):
    return "bytes inside " + x


def EA(t):
    return "an extended attribute of type %s in the extended attribute space of path P" % t


ROWS = [
    ("volStructDesc", VRS, "fixed"),
    ("beginningExtendedAreaDesc", VRS + ", identifier BEA01", "fixed"),
    ("terminatingExtendedAreaDesc", VRS + ", identifier TEA01", "fixed"),
    ("NSRDesc", VRS + ", identifier NSR02 or NSR03", "fixed"),
    ("bootDesc", VRS + ", identifier BOOT2", "fixed"),
    ("tag", IN("any tagged descriptor") + " (the first 16 bytes)", "in-structure"),
    ("genericDesc", "any tagged descriptor, located by its own reference", "vds"),
    ("anchorVolDescPtr", ANCH, "fixed"),
    ("primaryVolDesc", VDS.format(t=1), "vds"),
    ("volDescPtr", VDS.format(t=3), "vds"),
    ("impUseVolDesc", VDS.format(t=4), "vds"),
    ("partitionDesc", VDS.format(t=5), "vds"),
    ("logicalVolDesc", VDS.format(t=6), "vds"),
    ("unallocSpaceDesc", VDS.format(t=7), "vds"),
    ("terminatingDesc", VDS.format(t=8) + " (also the end of a file set descriptor sequence)", "vds"),
    ("genericPartitionMap", "partition map i of the logical volume descriptor (after its 440-byte fixed part, in order, each of its own length)", "in-structure"),
    ("genericPartitionMap1", "partition map i (type 1) of the logical volume descriptor", "in-structure"),
    ("genericPartitionMap2", "partition map i (type 2) of the logical volume descriptor", "in-structure"),
    ("udfPartitionMap2", "partition map i (type 2) of the logical volume descriptor", "in-structure"),
    ("virtualPartitionMap", "partition map i (type 2, *UDF Virtual Partition) of the logical volume descriptor", "in-structure"),
    ("sparablePartitionMap", "partition map i (type 2, *UDF Sparable Partition) of the logical volume descriptor", "in-structure"),
    ("metadataPartitionMap", "partition map i (type 2, *UDF Metadata Partition) of the logical volume descriptor", "in-structure"),
    ("logicalVolIntegrityDesc", "the logical volume integrity descriptor (the first extent of the LVD's integrity sequence; the last LVID of the sequence)", "field-block"),
    ("logicalVolIntegrityDescImpUse", IN("the logical volume integrity descriptor") + " (after the free space and size tables)", "in-structure"),
    ("logicalVolHeaderDesc", IN("the logical volume integrity descriptor") + " (its logical volume contents use, 32 bytes)", "in-structure"),
    ("fileSetDesc", "the file set descriptor (the LVD's logical volume contents use)", "field-block"),
    ("partitionHeaderDesc", IN("the partition descriptor") + " (its partition contents use, 128 bytes)", "in-structure"),
    ("spaceBitmapDesc", "the space bitmap descriptor (or unallocated space entry) of partition p (partitionHeaderDesc.unallocSpaceBitmap)", "field-block"),
    ("unallocSpaceEntry", "the space bitmap descriptor (or unallocated space entry) of partition p (partitionHeaderDesc.unallocSpaceTable)", "field-block"),
    ("partitionIntegrityEntry", "the partition integrity entry of partition p (partitionHeaderDesc.partitionIntegrityTable)", "field-block"),
    ("fileEntry", FE, "path"),
    ("extendedFileEntry", FE, "path"),
    ("icbtag", IN("a file entry, extended file entry, indirect entry, terminal entry or unallocated space entry") + " (bytes 16 to 36)", "in-structure"),
    ("indirectEntry", "the indirect entry reached by the ICB of path P (an allocation descriptor of strategy type 4 or 4096)", "path"),
    ("terminalEntry", "the terminal entry that ends the ICB hierarchy of path P", "path"),
    ("fileIdentDesc", "the FID of name N in directory P", "path"),
    ("short_ad", AD + " (short form)", "file-offset"),
    ("long_ad", AD + " (long form); also the FSD's root directory ICB and next extent", "file-offset"),
    ("ext_ad", AD + " (extended form)", "file-offset"),
    ("allocExtDesc", "the allocation extent descriptor n of path P", "file-offset"),
    ("extent_ad", IN("the descriptor that holds it (main or reserve extent of the anchor, integrity sequence extent of the LVD)"), "in-structure"),
    ("lb_addr", IN("the long_ad, FSD, partition map or sparing field that holds it"), "in-structure"),
    ("charspec", IN("the descriptor that holds it (PVD, LVD, FSD, IUVD)"), "in-structure"),
    ("timestamp", IN("the descriptor that holds it (PVD, FSD, file entry, extended attributes)"), "in-structure"),
    ("regid", IN("the descriptor that holds it (LVD and FSD domain identifiers, implementation identifiers, IUVD)"), "in-structure"),
    ("domainIdentSuffix", IN("a domain identifier regid") + " (its 8 suffix bytes: UDFRevision, domain flags)", "in-structure"),
    ("UDFIdentSuffix", IN("a UDF identifier regid") + " (UDFRevision, OS class, OS identifier)", "in-structure"),
    ("impIdentSuffix", IN("an implementation identifier regid") + " (OS class, OS identifier)", "in-structure"),
    ("appIdentSuffix", IN("an application identifier regid"), "in-structure"),
    ("impUseVolDescImpUse", IN("the implementation use volume descriptor") + " (its implementation use, 460 bytes)", "in-structure"),
    ("extendedAttrHeaderDesc", "the extended attribute space of the file entry of path P (its first bytes, l_ea bytes in all)", "path"),
    ("genericFormat", EA("any"), "path"),
    ("charSetInfo", EA("3"), "path"),
    ("altPerms", EA("4"), "path"),
    ("fileTimesExtAttr", EA("5"), "path"),
    ("infoTimesExtAttr", EA("6"), "path"),
    ("deviceSpec", EA("12"), "path"),
    ("impUseExtAttr", EA("2048"), "path"),
    ("appUseExtAttr", EA("65536"), "path"),
    ("freeEaSpace", "the FreeEASpace implementation use extended attribute of path P", "path"),
    ("DVDCopyrightImpUse", "the DVD copyright management implementation use extended attribute of path P", "path"),
    ("LVExtensionEA", "the logical volume extension implementation use extended attribute of the file entry of path P", "path"),
    ("allocDescImpUse", IN("a long_ad") + " (its 6 implementation use bytes)", "in-structure"),
    ("pathComponent", "path component i of the file data of the symlink at path P (in-ICB data or extent data)", "path"),
    ("sparingTable", SP, "field-block"),
    ("sparingEntry", "entry j of the sparing table i (after its 56-byte header)", "field-block"),
    ("virtualAllocationTable15", "the VAT file entry (the last recorded block of a virtual partition): 1.50 form, the 36-byte trailer at the end of its file data", "field-block"),
    ("virtualAllocationTable20", "the VAT file entry (the last recorded block of a virtual partition): 2.00 form, the header at the start of its file data", "field-block"),
    ("mbr", "sector 0 of the device (the partition table at byte 446)", "fixed"),
    ("mbr_partition", "entry k of the partition table in sector 0 of the device (byte 446 + 16 * k)", "fixed"),
    ("metadata file", MD, "field-block"),
    ("metadata mirror file", MD, "field-block"),
    ("metadata bitmap file", MD, "field-block"),
    ("sector", "a whole sector of the volume: sector s at byte s * block size", "fixed"),
    ("data block", "a block of the data of path P: the block mapping file offset <n> of the file entry of path P", "file-offset"),
]
ALIAS = {"metadata file": "metadataPartitionMap", "metadata mirror file": "metadataPartitionMap",
         "metadata bitmap file": "metadataPartitionMap", "sector": "volStructDesc", "data block": "fileEntry"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--lists", default=".corpus-work/udf/lists/on-disk")
    ap.add_argument("--out", default="catalog/udf/locators.tsv")
    a = ap.parse_args()
    L = Path(a.lists)
    ptr, size = {}, {}
    with open(L / "struct-fields.tsv", encoding="utf-8", newline="") as f:
        r = list(csv.reader(f, delimiter="\t"))
    h = r[0]
    for src in ("linux", "udftools", "src"):
        for x in r[1:]:
            d = dict(zip(h, x))
            if d["source"] == src and d["struct"] not in ptr:
                ptr[d["struct"]] = d["pointer"]
                size[d["struct"]] = d["struct_size"] if not d.get("tail") else ""
    with open(L / "spec-layout.tsv", encoding="utf-8", newline="") as f:
        sr = list(csv.reader(f, delimiter="\t"))
    spec = sr[1][4] if len(sr) > 1 else ""
    names = [n for n, *_ in ROWS]
    if len(set(names)) != len(names) or not spec:
        print("duplicate rows or no spec-layout row")
        return 1
    nop = []
    with open(a.out, "w", encoding="utf-8", newline="\n") as f:
        f.write("structure\tsize\tlocator\tkind\tpointer\n")
        for n, loc, kind in ROWS:
            k = ALIAS.get(n, n)
            p = ptr.get(k) or ""
            if not p:
                nop.append(n)
                p = spec
            f.write(f"{n}\t{size.get(k, '') if k == n else ''}\t{loc}\t{kind}\t{p}\n")
    print(f"rows={len(ROWS)} spec-pointer-fallback={nop}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
