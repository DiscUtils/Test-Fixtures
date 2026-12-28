#!/usr/bin/env python3
"""Write locators.tsv (columns `structure size locator kind pointer`; rules.md section 5).

Usage: python make-locators.py --lists .corpus-work/iso9660/lists/on-disk --out catalog/iso9660/locators.tsv
Needs struct-fields.tsv and spec-layout.tsv in --lists. A field edit's `structure` starts with a row's name, then the instance
("directory record of path /a in tree plain"); names carry no leading "the". `size` is in bytes, empty when it varies.
`kind`: fixed (a place the geometry gives) or field (found through a field or a path). Offsets are 0-based from the start of the
named structure (a system use entry: from its signature). A pointer "@<struct>" is taken from struct-fields.tsv, "#<clause>"
from spec-layout.tsv. Exits non-zero on a duplicate row, an unresolved pointer, or a listed struct or layout with no row.
"""
import argparse
import csv
import sys
from pathlib import Path

LI = "libisofs:libisofs/"
SC = "schilytools:mkisofs/"
FX, FD = "fixed", "field"

D = "the volume descriptor at sector s+16+n (s = first sector of the session, 0 for the first; 2048 bytes)"


def desc(t):
    return t + " in the volume descriptor sequence (sector s+16+n)"


REC = "the directory record of path P in tree T (walk the parent's extent by the length byte; a zero length skips to the next block)"
SUA = "the system use area of the directory record of P (after 33 + LEN_FI + pad, then SP's skip bytes) or a continuation area of P"


def su(sig, extra=""):
    return f"the system use entry {sig} (occurrence n) of path P: in {SUA}; offsets from the signature{extra}"


def part(of, what):
    return f"{what} of {of}; offsets from the part's start"


CAT = "the boot catalog: the block named by le32 at offset 71 of the boot record descriptor"
XAR = "the extended attribute record of path P: block `extent` of its directory record, ext_attr_length blocks"
PT = "the path table (little-endian at le32 offset 140, optional 144; big-endian at be32 offset 148, optional 152) of descriptor d"

# name, size, locator, kind, pointer
ROWS = [
    ("system area", 32768, "sectors s+0 to s+15 (boot code, partition tables of hybrid images, unused)", FX, LI + "ecma119.c:3083"),
    ("sector", 2048, "`sector N`: the 2048 bytes at N times 2048, whatever is there (a break puts a copy where a careless reader looks)", FX, LI + "ecma119.c:3083"),
    ("volume descriptor", 2048, D, FX, "@iso_volume_descriptor"),
    ("primary descriptor", 2048, desc("the primary descriptor (type 1)"), FX, "@iso_primary_descriptor"),
    ("supplementary descriptor", 2048, desc("a supplementary descriptor (type 2, version 1)"), FX, "@iso_supplementary_descriptor"),
    ("first supplementary descriptor", 2048, desc("the first supplementary descriptor (type 2, version 1)"), FX, "@iso_supplementary_descriptor"),
    ("enhanced descriptor", 2048, desc("the enhanced descriptor (type 2, version 2)"), FX, "#9.5 "),
    ("boot record descriptor", 2048, desc("the boot record descriptor (type 0)"), FX, "@cdrkit:eltorito_boot_descriptor"),
    ("volume partition descriptor", 2048, desc("the volume partition descriptor (type 3)"), FX, "#9.6 "),
    ("volume descriptor set terminator", 2048, desc("the terminator (type 255)"), FX, "#9.3 "),
    ("XA marker", 8, "offset 1024 of the primary or first supplementary descriptor (CD-ROM XA identifier)", FX, "#C.5.2"),
    ("root directory record", 34, "offset 156 of the primary, supplementary or enhanced descriptor d", FD, "#9.4 "),
    ("volume date and time", 17, "a 17-byte date field of descriptor d (offsets 813, 830, 847, 864)", FX, "#9.4.27.2"),
    ("High Sierra volume descriptor", 2048, "a descriptor of a High Sierra disc (identifier CDROM), sector 16+n", FX, "@hs_volume_descriptor"),
    ("High Sierra primary descriptor", 2048, "the primary descriptor of a High Sierra disc, sector 16+n", FX, "@hs_primary_descriptor"),
    ("path table", None, PT, FD, "#10.4 "),
    ("path table record", 8, "the path table record n of " + PT + "; fixed part", FD, "@iso_path_table"),
    ("path table record identifier", None, part("path table record n", "the directory identifier (LEN_DI bytes at offset 8)"), FD, "#10.4 "),
    ("path table record padding", 1, part("path table record n", "the padding byte present when LEN_DI is odd"), FD, "#10.4 "),
    ("directory record", 33, REC + "; fixed part", FD, "@iso_directory_record"),
    ("section", 33, "the directory record of section n of path P (the n-th consecutive record of the name); fixed part", FD, "@iso_directory_record"),
    ("directory record identifier", None, part("the directory record of P", "the file identifier (LEN_FI bytes at offset 33)"), FD, "#10.1 "),
    ("directory record padding", 1, part("the directory record of P", "the pad byte present when LEN_FI is even"), FD, "#10.1 "),
    ("system use area", None, part("the directory record of P", "the system use bytes after identifier and pad"), FD, "#10.1 "),
    ("recording date and time", 7, "offset 18 of the directory record of path P in tree T", FD, "#10.1.6"),
    ("extent", None, "the extent of path P: block (extent + ext_attr_length) of its directory record; file data or directory records", FD, "@iso_directory_record"),
    ("XA attributes", 14, "the 14-byte CD-ROM XA record at the start of the system use area of the directory record of path P", FD, SC + "iso9660.h:324"),
    ("extended attribute record", None, XAR + "; offsets from its start (fixed part 250 bytes)", FD, "@src:iso_extended_attributes"),
    ("XAR application use", None, part(XAR, "the application use (from offset 250, LEN_AU bytes)"), FD, "#10.5 "),
    ("XAR escape sequences", None, part(XAR, "the escape sequences (after application use, LEN_ESC bytes)"), FD, "#10.5 "),
    ("continuation area", None, "the continuation area n of path P: (block, offset, length) of the n-th CE entry", FD, "@SU_CE_s"),
    ("system use entry", None, su("S", "; any signature (header: signature 2, length 1, version 1)"), FD, "@rock_ridge"),
    ("system use entry SP", 7, su("SP"), FD, "@SU_SP_s"),
    ("system use entry CE", 28, su("CE"), FD, "@SU_CE_s"),
    ("system use entry PD", None, su("PD"), FD, "@rock_ridge"),
    ("system use entry ST", 4, su("ST"), FD, "src:sys/fs/cd9660/cd9660_rrip.c:588"),
    ("system use entry ER", None, su("ER", "; fixed part 8 bytes"), FD, "@SU_ER_s"),
    ("system use entry ES", 5, su("ES"), FD, LI + "rockridge.c:954"),
    ("system use entry RR", 5, su("RR"), FD, "@RR_RR_s"),
    ("system use entry PX", 44, su("PX", "; 36 bytes without the file serial number"), FD, "@RR_PX_s"),
    ("system use entry PN", 20, su("PN"), FD, "@RR_PN_s"),
    ("system use entry SL", None, su("SL", "; fixed part 5 bytes"), FD, "@RR_SL_s"),
    ("system use entry NM", None, su("NM", "; fixed part 5 bytes"), FD, "@RR_NM_s"),
    ("system use entry CL", 12, su("CL"), FD, "@RR_CL_s"),
    ("system use entry PL", 12, su("PL"), FD, "@RR_PL_s"),
    ("system use entry RE", 4, su("RE"), FD, LI + "rockridge.c:317"),
    ("system use entry TF", None, su("TF", "; fixed part 5 bytes"), FD, "@RR_TF_s"),
    ("system use entry SF", None, su("SF"), FD, "@rock_ridge"),
    ("system use entry ZF", 16, su("ZF"), FD, "@RR_ZF_s"),
    ("system use entry AL", None, su("AL", " (AAIP)"), FD, LI + "rockridge.c:688"),
    ("system use entry AA", None, su("AA", " (Apple, or older AAIP)"), FD, SC + "rock.c:298"),
    ("ER texts", None, part("the ER entry of P", "the identifier, descriptor and source strings (from offset 8)"), FD, "@SU_ER_s"),
    ("NM name", None, part("NM occurrence n of P", "the name bytes (from offset 5)"), FD, "@RR_NM_s"),
    ("SL components", None, part("SL occurrence n of P", "the component area (from offset 5)"), FD, "@RR_SL_s"),
    ("SL component", None, part("SL occurrence n of P", "component i (flags, length, content)"), FD, "@SL_component"),
    ("TF stamps", None, part("TF occurrence n of P", "the time stamps (from offset 5, 7 or 17 bytes each, in flag order)"), FD, "@RR_TF_s"),
    ("AL components", None, part("AL or AA occurrence n of P", "the AAIP component records (from offset 5)"), FD, LI + "rockridge.c:688"),
    ("boot catalog", None, CAT, FD, LI + "eltorito.h:42"),
    ("boot catalog entry", 32, "the boot catalog entry n (32 bytes at 32*n of " + CAT + ")", FD, "@libisofs:el_torito_default_entry"),
    ("boot catalog validation entry", 32, "boot catalog entry 0", FD, "@libisofs:el_torito_validation_entry"),
    ("boot catalog default entry", 32, "boot catalog entry 1 (initial/default entry)", FD, "@libisofs:el_torito_default_entry"),
    ("boot catalog section header", 32, "the section header entry of section i of the boot catalog", FD, "@libisofs:el_torito_section_header"),
    ("boot catalog section entry", 32, "section entry j of section i of the boot catalog", FD, "@libisofs:el_torito_section_entry"),
    ("boot catalog entry extension", 32, "the extension entry following a section entry of the boot catalog", FD, "@src:_boot_catalog_section_entry_extension"),
    ("boot image", None, "the boot image of catalog entry n: the block named by the entry's load RBA", FD, "@libisofs:el_torito_default_entry"),
    ("boot info table", 56, "offset 8 of the boot image of catalog entry n (patched in by the writer)", FD, LI + "eltorito.c:32"),
    ("zisofs file header", 16, "the start of the extent of path P when its data is zisofs-compressed", FD, LI + "filters/zisofs.c:299"),
    ("zisofs block pointers", None, "after the zisofs file header in the extent of path P: one offset per block and an end offset", FD, LI + "filters/zisofs.c:881"),
    ("TRANS.TBL", None, "the extent of the translation table file of directory P", FD, "cdrkit:genisoimage/tree.c:654"),
]

# struct names of struct-fields.tsv covered by a row under another name
COVER = {
    "src:_boot_volume_descriptor": "boot record descriptor",
    "cdrkit:eltorito_validation_entry": "boot catalog validation entry",
    "cdrkit:eltorito_defaultboot_entry": "boot catalog default entry",
    "src:_boot_catalog_validation_entry": "boot catalog validation entry",
    "src:_boot_catalog_initial_entry": "boot catalog default entry",
    "src:_boot_catalog_section_header": "boot catalog section header",
    "src:_boot_catalog_section_entry": "boot catalog section entry",
}
# spec-layout groups -> row
LAYOUT = {
    "9.1": "volume descriptor", "9.2": "boot record descriptor", "9.3": "volume descriptor set terminator",
    "9.4": "primary descriptor", "9.5": "supplementary descriptor", "9.6": "volume partition descriptor",
    "10.1": "directory record", "10.4": "path table record", "10.5": "extended attribute record",
    "9.4.27.2": "volume date and time", "10.1.6": "recording date and time", "10.1.7": "directory record",
    "9.5.4": "supplementary descriptor", "10.5.4": "extended attribute record", "C.5.2": "XA marker",
}


def rows_of(p):
    with open(p, encoding="utf-8", newline="") as f:
        r = list(csv.reader(f, delimiter="\t", quoting=csv.QUOTE_NONE))
    return [dict(zip(r[0], x)) for x in r[1:] if x]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--lists", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    L = Path(a.lists)
    structs, clauses = {}, {}
    for d in rows_of(L / "struct-fields.tsv"):
        structs.setdefault(d["group"], d["ref"])
    for d in rows_of(L / "spec-layout.tsv"):
        clauses.setdefault(d["group"], d["ref"])
    names = [r[0] for r in ROWS]
    bad = [n for n in set(names) if names.count(n) > 1]
    out, used = [], set()
    for name, size, loc, kind, ptr in ROWS:
        if ptr.startswith("@"):
            used.add(ptr[1:])
            ptr = structs.get(ptr[1:], "")
        elif ptr.startswith("#"):
            key = ptr[1:].strip()
            ptr = next((v for g, v in clauses.items() if g.split()[0] == key), "")
        if not ptr:
            bad.append(name)
        out.append((name, "" if size is None else str(size), loc, kind, ptr))
    bad += [s for s in structs if s not in used and COVER.get(s) not in names]
    bad += [g for g in clauses if LAYOUT.get(g.split()[0]) not in names]
    if bad:
        print("FAILED:", "; ".join(bad))
        return 1
    with open(a.out, "w", encoding="utf-8", newline="\n") as f:
        f.write("structure\tsize\tlocator\tkind\tpointer\n")
        for r in out:
            f.write("\t".join(r) + "\n")
    print(f"rows={len(out)} fixed={sum(r[3] == FX for r in out)} field={sum(r[3] == FD for r in out)} "
          f"structs={len(structs)} layouts={len(clauses)} uncovered=0")
    return 0


if __name__ == "__main__":
    sys.exit(main())
