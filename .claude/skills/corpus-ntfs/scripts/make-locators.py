#!/usr/bin/env python3
"""Write locators.tsv (structure, size, locator, kind, pointer) for the NTFS catalog.

Run:  python make-locators.py --lists <lists dir> --out <locators.tsv> [--src <source cache>]
Needs: <lists>/on-disk/{structs,spec-ms,spec-libfsntfs}.tsv and, for structures no list names, the pinned
       sources under --src (default $CORPUS_SRC, else ~/.cache/corpus-src).
size is empty for variable parts; offsets count from the start of the named part. A row's name is what
an edit's `structure` starts with, followed by the instance ("file record 5"). Reference kinds are those of
rules.md section 5. Self-check: every structure of the three lists (a group with offset:length values)
is claimed by a row; exits non-zero otherwise, or when a pointer is not found.
"""
import argparse
import csv
import os
import re
import sys
from pathlib import Path


def die(msg):
    sys.exit(f"make-locators: {msg}")


# (name, size, locator, kind, pointer, covers)
# pointer: "L:<struct of structs.tsv>", "M:<group of spec-ms.tsv>", "A:<group of spec-libfsntfs.tsv>",
#          or "<source>|<path>|<regex>" (first matching line). covers: further list structures, ';'-separated.
F, P = "fixed", "field"
REC = "file record N (by the runs of $MFT)"
ATT = "attribute T, name S, instance I of file record N"


def val(t):
    return f"the value of attribute {t} of file record N (resident: at value offset; non-resident: through its runs)"


NODE = "the index root of folder P, or index block with VCN N of folder P"
LOG = "$LogFile (file record 2), unnamed $DATA"
CLI = "client data of a log record on a record page of $LogFile, after the NTFS log record header"
ADOC = "libfsntfs|documentation/New Technologies File System (NTFS).asciidoc|"

ROWS = [
    # boot sector and plain places
    ("boot sector", 512, "sector 0 of the volume", F, "L:NTFS_BOOT", "A:The volume header;A:The volume header (2)"),
    ("the boot sector", 512, "sector 0 of the volume", F, "L:NTFS_BOOT", ""),
    ("copy of the boot sector", 512, "last sector of the image (outside the size in the boot sector)", F, "L:NTFS_BOOT", ""),
    ("the copy of the boot sector", 512, "last sector of the image (outside the size in the boot sector)", F, "L:NTFS_BOOT", ""),
    ("sector", None, "sector N of the volume", F, "L:NTFS_BOOT", ""),
    ("cluster", None, "cluster N = byte N * cluster size of the volume", F, "L:NTFS_BOOT", ""),
    ("bit", None, "the bit of cluster N in $Bitmap (file record 6), least significant bit first", P, ADOC + r"LSB is the first bit", ""),
    ("the bit", None, "the bit of cluster N in $Bitmap (file record 6), least significant bit first", P, ADOC + r"LSB is the first bit", ""),
    ("byte", 1, "byte N of file record N after its fixups are undone", P, "L:MFT_REC", ""),
    # file records and $MFT
    ("file record", None, REC, P, "L:MFT_REC", ""),
    ("mirror record", None, "mirror record N: record N inside $MFTMirr, at the boot sector's second MFT cluster", P, "L:NTFS_BOOT", ""),
    ("file record header", 48, f"start of {REC} (3.1 layout; 42 bytes before 3.0)", P, "L:MFT_REC", "M:FILE_RECORD_SEGMENT_HEADER;A:MFT entry header"),
    ("multi sector header", 8, "start of a file record, index block, restart page or record page", P, "M:MULTI_SECTOR_HEADER", ""),
    ("record header", 16, "start of a file record, index block or restart page: signature, update sequence, LSN", P, "L:NTFS_RECORD_HEADER", ""),
    ("update sequence array", None, "at the update sequence offset of the record header", P, "M:MULTI_SECTOR_HEADER", "A:The fix-up values"),
    ("MFT reference", 8, "a reference field: record number (6 bytes) and sequence number", P, "M:MFT_SEGMENT_REFERENCE", "L:MFT_REF;A:The file reference"),
    ("MFT bitmap", None, val("$BITMAP of record 0"), P, ADOC + r"LSB is the first bit", ""),
    # attributes
    ("attribute", None, ATT, P, "L:ATTRIB", ""),
    ("attribute area", None, "from the first attribute offset of the file record header to its used size", P, "L:MFT_REC", ""),
    ("attribute header", 16, f"start of {ATT}", P, "L:ATTRIB", "M:ATTRIBUTE_RECORD_HEADER;A:MFT attribute header"),
    ("resident attribute header", 24, f"start of {ATT}, form resident", P, "L:ATTR_RESIDENT", "A:Resident MFT attribute"),
    ("non-resident attribute header", 64, f"start of {ATT}, form non-resident, without the total size", P, "L:ATTR_NONRESIDENT", "A:Non-resident MFT attribute"),
    ("compressed non-resident attribute header", 72, f"start of {ATT}, non-resident and compressed or sparse (has the total size)", P, "L:ATTR_NONRESIDENT", ""),
    ("attribute name", None, "at the name offset of the attribute header", P, ADOC + r"== Attribute name", ""),
    ("resident value", None, "at the value offset of the resident attribute header", P, "L:ATTR_RESIDENT", ""),
    ("run list", None, f"at the run list offset of {ATT}", P, ADOC + r"== Data runs", ""),
    ("run", None, f"the k-th run of {ATT}: found by walking the run list", P, ADOC + r"== Data runs", ""),
    ("the k-th run", None, "the k-th run of that attribute", P, ADOC + r"== Data runs", ""),
    ("attribute end marker", 4, "type code 0xFFFFFFFF after the last attribute of a file record", P, "M:attribute list terminator", "") ,
    ("attribute list", None, val("$ATTRIBUTE_LIST (0x20)"), P, "L:ATTR_LIST_ENTRY", ""),
    ("attribute list entry", 26, "the k-th entry of the attribute list of file record N; steps by its record length", P, "L:ATTR_LIST_ENTRY", "M:ATTRIBUTE_LIST_ENTRY;A:The attribute list entry header"),
    ("attribute list entry name", None, "at the name offset of the attribute list entry", P, "L:ATTR_LIST_ENTRY", ""),
    # data, compression
    ("data value", None, val("$DATA, name S"), P, "L:ATTR_RESIDENT", ""),
    ("stream content", None, "byte offset in the named stream of file record N, through its runs", P, "L:ATTR_NONRESIDENT", ""),
    ("compression unit", None, "the clusters of compression unit K of a compressed $DATA, through its runs", P, "L:ATTR_NONRESIDENT", ""),
    ("LZNT1 chunk header", 2, "start of a chunk inside a compression unit", P, "linux|fs/ntfs3/lznt.c|LZNT_CHUNK_SIZE \\+ sizeof", ""),
    ("LZNT1 chunk data", None, "after the chunk header", P, "linux|fs/ntfs3/lznt.c|LZNT_CHUNK_SIZE", ""),
    ("WOF chunk offset table", None, "start of the WofCompressedData stream of file record N", P, ADOC + r"== Windows Overlay Filter \(WOF\) compressed data", "A:Windows Overlay Filter (WOF) compressed data"),
    ("WOF chunk", None, "chunk K of the WofCompressedData stream, after the offset table", P, ADOC + r"== Windows Overlay Filter \(WOF\) compressed data", ""),
    ("interix file", None, "unnamed $DATA of a system file holding an Interix type magic (size 24 for a device)", P, "L:ntfs-3g:INTX_FILE", ""),
    # standard information, file name, ids, volume
    ("standard information", 72, val("$STANDARD_INFORMATION (0x10), 3.x form"), P, "L:ATTR_STD_INFO5", "M:STANDARD_INFORMATION;L:ntfs-3g:STANDARD_INFORMATION;A:The standard information attribute"),
    ("short standard information", 48, val("$STANDARD_INFORMATION (0x10), 1.2 form"), P, "L:ATTR_STD_INFO", ""),
    ("file name attribute", 66, val("$FILE_NAME (0x30)") + "; also the key of a $I30 entry", P, "L:ATTR_FILE_NAME", "M:FILE_NAME;A:The file name attribute"),
    ("file name", None, "the name after the 66 fixed bytes of a $FILE_NAME value", P, "L:ATTR_FILE_NAME", "L:le_str"),
    ("duplicated information", 56, "at offset 8 of a $FILE_NAME value: times, sizes, flags", P, "L:NTFS_DUP_INFO", ""),
    ("object id value", 64, val("$OBJECT_ID (0x40, from 3.0)") + " (may be 16 bytes long)", P, "L:OBJECT_ID", "A:The object identifier attribute"),
    ("GUID", 16, "a GUID field of an object id, reparse buffer or log structure", P, "L:GUID", ""),
    ("volume version value", None, val("$VOLUME_VERSION (0x40, 1.2)"), P, "M:5.2 NTFS Attribute Types", ""),
    ("symbolic link value", None, val("$SYMBOLIC_LINK (0xC0, 1.2)"), P, "M:5.2 NTFS Attribute Types", ""),
    ("volume name", None, val("$VOLUME_NAME (0x60) of record 3"), P, ADOC + r"== The volume name attribute", ""),
    ("volume information", 12, val("$VOLUME_INFORMATION (0x70) of record 3"), P, "L:VOLUME_INFO", "A:The volume information attribute"),
    ("attribute definition entry", 160, "entry K of the $DATA of $AttrDef (file record 4)", P, "L:ATTR_DEF_ENTRY", "A:The attribute types (2)"),
    ("attribute definition table", None, "$DATA of $AttrDef (file record 4)", P, "L:ATTR_DEF_ENTRY", ""),
    ("up-case table", 131072, "unnamed $DATA of $UpCase (file record 10): 65536 16-bit words", P, "ntfs-3g|ntfsprogs/mkntfs.c|struct UPCASEINFO \\{", ""),
    ("up-case information", 32, "the $Info stream of $UpCase (file record 10)", P, "ntfs-3g|ntfsprogs/mkntfs.c|struct UPCASEINFO \\{", ""),
    ("bad cluster stream", None, "the $Bad stream of $BadClus (file record 8)", P, ADOC + r"\$BadClus", ""),
    ("cluster bitmap", None, "unnamed $DATA of $Bitmap (file record 6)", P, ADOC + r"LSB is the first bit", ""),
    # indexes
    ("index root", None, "the index root of folder P: resident value of $INDEX_ROOT, name $I30 (or the view index named)", P, "L:INDEX_ROOT", ""),
    ("the index root", None, "the index root of folder P: resident value of $INDEX_ROOT", P, "L:INDEX_ROOT", ""),
    ("index root header", 16, "first 16 bytes of the index root value", P, "L:INDEX_ROOT", "A:The index root header"),
    ("index block", None, "index block with VCN N of folder P: inside $INDEX_ALLOCATION through its runs", P, "L:INDEX_BUFFER", "A:Block based storage"),
    ("index block header", 40, "start of index block with VCN N of folder P, node header included", P, "L:INDEX_BUFFER", ""),
    ("index node header", 16, f"after the index root header, or at offset 24 of an index block: {NODE}", P, "L:INDEX_HDR", "A:The index node header"),
    ("index bitmap", None, val("$BITMAP, name $I30 or the view index"), P, ADOC + r"LSB is the first bit", ""),
    ("index entry", None, f"the k-th entry of that node ({NODE})", P, "L:NTFS_DE", "A:The index value"),
    ("the k-th entry", None, "the k-th entry of that node", P, "L:NTFS_DE", ""),
    ("index entry header", 16, "start of the k-th entry of that node", P, "L:NTFS_DE", "A:The index entry header"),
    ("index entry key", None, "after the 16-byte index entry header", P, "L:NTFS_DE", ""),
    ("index entry subnode VCN", 8, "last 8 bytes of an entry that has a sub-node", P, "L:NTFS_DE", ""),
    # security
    ("security descriptor", 20, val("$SECURITY_DESCRIPTOR (0x50)") + ", or the body of an $SDS entry: self-relative header", P, "L:SECURITY_DESCRIPTOR_RELATIVE", ""),
    ("ACL", 8, "at the DACL or SACL offset of a security descriptor", P, "L:ACL", ""),
    ("ACE header", 4, "the k-th ACE of an ACL", P, "L:ACE_HEADER", ""),
    ("ACE body", None, "after the ACE header: mask, SID, data", P, "L:ACE_HEADER", ""),
    ("SID", 8, "at an owner, group or ACE SID offset: fixed part", P, "L:SID", ""),
    ("SID sub-authorities", None, "after the 8 fixed bytes of a SID", P, "L:SID", ""),
    ("SDS stream", None, "the $SDS stream of $Secure (file record 9)", P, ADOC + r"== Security descriptor \(\$SDS\) data stream", ""),
    ("SDS entry header", 20, "the entry at the offset an $SII or $SDH entry gives, in the $SDS stream", P, "L:SECURITY_HDR", "A:Security descriptor ($SDS) data stream"),
    ("SDS entry descriptor", None, "after the 20-byte $SDS entry header", P, "L:SECURITY_HDR", ""),
    ("SDS entry copy", None, "the copy of an $SDS entry, 256 KiB after the original", P, "linux|fs/ntfs3/ntfs.h|SecurityDescriptorsBlockSize", ""),
    ("security key", 8, "hash and security id, the key of an $SDH entry", P, "L:SECURITY_KEY", ""),
    ("SII index entry", 40, "the k-th entry of that node of index $SII of record 9", P, "L:NTFS_DE_SII", ""),
    ("SII entry data", 20, "data part of an $SII entry", P, "L:SECURITY_HDR", "A:The security descriptor identifier index value"),
    ("SDH index entry", 48, "the k-th entry of that node of index $SDH of record 9", P, "L:NTFS_DE_SDH", ""),
    ("SDH entry data", 20, "data part of an $SDH entry", P, "L:SECURITY_HDR", "A:The security descriptor hash index value"),
    # reparse points
    ("reparse point", None, val("$REPARSE_POINT (0xC0)"), P, "L:REPARSE_POINT", ""),
    ("reparse data header", 8, "first 8 bytes of a $REPARSE_POINT value with a Microsoft tag", P, "M:2.1.2.2 REPARSE_DATA_BUFFER", "L:REPARSE_DATA_BUFFER;A:The reparse point"),
    ("GUID reparse data header", 24, "first 24 bytes of a $REPARSE_POINT value with a non-Microsoft tag", P, "M:2.1.2.3 REPARSE_GUID_DATA_BUFFER", "L:REPARSE_POINT"),
    ("symbolic link reparse buffer", 20, "a $REPARSE_POINT value with the symlink tag, header included", P, "M:2.1.2.4 Symbolic Link Reparse Data Buffer", "A:Symbolic link reparse data"),
    ("mount point reparse buffer", 16, "a $REPARSE_POINT value with the mount point tag, header included", P, "M:2.1.2.5 Mount Point Reparse Data Buffer", "A:Junction or mount point reparse data"),
    ("reparse path buffer", None, "after the fixed part of a symlink or mount point buffer", P, "M:2.1.2.4 Symbolic Link Reparse Data Buffer", ""),
    ("NFS reparse buffer", 16, "a $REPARSE_POINT value with the NFS tag, header included", P, "M:2.1.2.6 Network File System (NFS) Reparse Data Buffer", ""),
    ("LX symlink reparse buffer", 12, "a $REPARSE_POINT value with the LX symlink tag, header included", P, "M:2.1.2.7 LX SYMLINK REPARSE_DATA_BUFFER", ""),
    ("WOF reparse buffer", 24, "a $REPARSE_POINT value with the WOF tag, header included", P, ADOC + r"== Windows Overlay Filter \(WOF\) reparse data", "A:Windows Overlay Filter (WOF) reparse data"),
    ("WCI reparse data", 26, "the data of a WCI $REPARSE_POINT value (offsets from after the 8-byte header)", P, ADOC + r"== Windows Container Isolation", "A:Windows Container Isolation (WCI) reparse data"),
    ("reparse data", None, "the data of a $REPARSE_POINT value after its header (dedup, cloud, app exec link, any other tag)", P, "M:2.1.2.1 Reparse Tags", ""),
    ("reparse index key", 12, "key of an entry of index $R of $Extend\\$Reparse: tag and file reference", P, "L:REPARSE_KEY", ""),
    ("reparse index entry", 32, "the k-th entry of that node of index $R of $Extend\\$Reparse", P, "L:NTFS_DE_R", ""),
    # EA, object id index, quota
    ("EA information", 8, val("$EA_INFORMATION (0xD0)"), P, "L:EA_INFO", "A:The (HPFS) extended attribute information"),
    ("EA entry header", 8, "the k-th entry of the $EA (0xE0) value", P, "L:EA_FULL", "A:The (HPFS) extended attribute"),
    ("EA entry name and value", None, "after the 8-byte EA entry header", P, "L:EA_FULL", "A:UNITATTR extended attribute value data"),
    ("object id index entry", 88, "the k-th entry of that node of index $O of $Extend\\$ObjId", P, "L:NTFS_DE_O", "L:ntfs-3g:OBJ_ID_INDEX_DATA;A:$ObjID:$O"),
    ("quota index entry", None, "the k-th entry of that node of index $Q of $Extend\\$Quota", P, "L:NTFS_DE_Q", ""),
    ("quota control entry", None, "data part of a $Q entry", P, "L:ntfs-3g:QUOTA_CONTROL_ENTRY", ""),
    ("quota owner index data", 8, "data part of an entry of index $O of $Extend\\$Quota", P, "L:ntfs-3g:QUOTA_O_INDEX_DATA", ""),
    # EFS, TxF
    ("EFS attribute header", 76, val("$LOGGED_UTILITY_STREAM (0x100), name $EFS"), P, "L:ntfs-3g:EFS_ATTR_HEADER", ""),
    ("EFS DF array header", 4, "at the DDF or DRF array offset of the EFS header", P, "L:ntfs-3g:EFS_DF_ARRAY_HEADER", ""),
    ("EFS DF header", 20, "the k-th entry of a DF array", P, "L:ntfs-3g:EFS_DF_HEADER", ""),
    ("EFS credential header", 28, "at the credential offset of a DF header", P, "L:ntfs-3g:EFS_DF_CREDENTIAL_HEADER", ""),
    ("EFS certificate thumbprint header", 20, "at the thumbprint header offset of a credential header", P, "L:ntfs-3g:EFS_DF_CERTIFICATE_THUMBPRINT_HEADER", ""),
    ("TxF data", 56, val("$LOGGED_UTILITY_STREAM (0x100), name $TXF_DATA"), P, ADOC + r"== Transactional data logged utility stream attribute", "A:Transactional data logged utility stream attribute"),
    ("TxF repair information", 8, "the $Repair stream of $Extend\\$RmMetadata", P, ADOC + r"== Resource manager repair configuration", "A:Resource manager repair configuration information"),
    ("TxF old page stream", 100, "the $Tops stream of $Extend\\$RmMetadata\\$Txf or $TxfLog\\$Tops", P, ADOC + r"== TxF Old Page Stream", "A:TxF Old Page Stream (TOPS) metadata"),
    # USN
    ("USN journal", None, "the $J stream of $Extend\\$UsnJrnl", P, ADOC + r"== USN change journal", ""),
    ("USN journal metadata", 32, "the $Max stream of $Extend\\$UsnJrnl", P, ADOC + r"== USN change journal metadata", "A:USN change journal metadata"),
    ("USN record", 60, "a version 2 record at byte N of $J: fixed part", P, ADOC + r"== USN change journal entry", "A:USN change journal entry"),
    ("USN record version 3", 76, "a version 3 record at byte N of $J: fixed part", P, "sdk-api|sdk-api-src/content/winioctl/ns-winioctl-usn_record_v3.md|title: USN_RECORD_V3", ""),
    ("USN record name", None, "at the name offset of a USN record", P, ADOC + r"== USN change journal entry", ""),
    # $LogFile
    ("restart page", None, "restart page 0 or 1 of $LogFile: at byte 0 and at one system page size", F, "L:RESTART_HDR", ""),
    ("restart page header", 32, "start of restart page 0 or 1 of $LogFile", F, "L:ntfs-3g:RESTART_PAGE_HEADER", "L:RESTART_HDR;A:Log File service restart page header"),
    ("restart area", 64, "at the restart area offset of the restart page header", P, "L:RESTART_AREA", "A:Notes"),
    ("log client record", 160, "the k-th client of the restart area", P, "L:CLIENT_REC", ""),
    ("log client id", 4, "a client id field of a log record", P, "L:CLIENT_ID", ""),
    ("record page", None, f"page K of {LOG}, after the restart and buffer pages", P, "L:RECORD_PAGE_HDR", ""),
    ("record page header", 64, f"start of a record page of {LOG}", P, "L:RECORD_PAGE_HDR", ""),
    ("log record", None, "the log record at an LSN on a record page of $LogFile", P, "L:LFS_RECORD_HDR", ""),
    ("log record header", 48, "start of a log record", P, "L:LFS_RECORD_HDR", ""),
    ("LFS record", 16, "the part of a record page header giving the last record's end", P, "L:LFS_RECORD", ""),
    ("NTFS log record header", 32, CLI + " (starts the client data: redo and undo operation)", P, "L:LOG_REC_HDR", ""),
    ("NTFS log record data", None, "after the NTFS log record header: cluster numbers, redo and undo data", P, "L:LOG_REC_HDR", ""),
    ("NTFS restart record", 64, "client data of a client restart record", P, "L:NTFS_RESTART", ""),
    ("restart table", 24, "header of a table dumped in a log record", P, "L:RESTART_TABLE", ""),
    ("restart table entry", None, "entry K of a restart table", P, "L:RESTART_TABLE", ""),
    ("attribute name entry", 4, "an entry of the dumped attribute names: fixed part", P, "L:ATTR_NAME_ENTRY", ""),
    ("open attribute entry", 40, "an entry of the open attribute table (version 1 log layout)", P, "L:OPEN_ATTR_ENRTY", ""),
    ("32-bit open attribute entry", 44, "an entry of the open attribute table (version 0 log layout)", P, "L:OPEN_ATTR_ENRTY_32", ""),
    ("dirty page entry", 32, "an entry of the dirty page table", P, "L:DIR_PAGE_ENTRY", ""),
    ("32-bit dirty page entry", 44, "an entry of the dirty page table (version 0 log layout)", P, "L:DIR_PAGE_ENTRY_32", ""),
    ("transaction entry", 40, "an entry of the transaction table", P, "L:TRANSACTION_ENTRY", ""),
    ("new attribute sizes", 32, "redo or undo data of SetNewAttributeSizes", P, "L:NEW_ATTRIBUTE_SIZES", ""),
    ("bitmap range", 8, "redo or undo data of a bitmap operation", P, "L:BITMAP_RANGE", ""),
    ("LCN range", 16, "redo or undo data of DeleteDirtyClusters", P, "L:LCN_RANGE", ""),
]

# list groups with offset:length values that are not on-disk structures, with the reason
SKIP = {}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--lists", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--src", default=os.environ.get("CORPUS_SRC") or str(Path.home() / ".cache" / "corpus-src"))
    a = ap.parse_args()
    versions = {"linux": "v7.3", "ntfs-3g": "2026.12.17", "libfsntfs": "20260827",
                "sdk-api": "656e9656bfaef34dd29cd7ee9e1146aec17e924c"}

    lists, structures = {}, set()
    for tag, name, col in (("L", "structs.tsv", "item"), ("M", "spec-ms.tsv", "group"), ("A", "spec-libfsntfs.tsv", "group")):
        path = Path(a.lists) / "on-disk" / name
        if not path.is_file():
            die(f"missing {path}")
        with path.open(encoding="utf-8", newline="") as f:
            for r in csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE):
                key = f"{tag}:{r[col]}"
                lists.setdefault(key, r["ref"])
                if re.fullmatch(r"\d+:\d+", r["value"]):
                    structures.add(key)

    def pointer(spec):
        if spec[:2] in ("L:", "M:", "A:"):
            if spec not in lists:
                die(f"no {spec} in the lists")
            return lists[spec]
        source, rel, rx = spec.split("|", 2)
        path = Path(a.src) / source / versions[source] / rel
        if not path.is_file():
            die(f"missing {path}")
        if rx.startswith("== "):  # an asciidoc heading of any level, with or without its [[anchor]]
            rx = r"^=+ (\[\[\w+\]\])?" + rx[3:]
        for n, line in enumerate(path.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            if re.search(rx, line):
                return f"{source}:{rel}:{n}"
        die(f"{rx!r} not found in {path}")

    claimed, names, out_rows = set(), set(), []
    for name, size, locator, kind, ptr, covers in ROWS:
        if name in names:
            die(f"duplicate row {name}")
        names.add(name)
        for c in [ptr] + covers.split(";"):
            if c[:2] in ("L:", "M:", "A:"):
                if c not in lists:
                    die(f"{name}: no {c} in the lists")
                claimed.add(c)
        out_rows.append((name, "" if size is None else str(size), locator, kind, pointer(ptr)))
    left = sorted(structures - claimed - set(SKIP))
    if left:
        die(f"structures of the lists without a row: {left}")

    out = Path(a.out)
    with out.open("w", encoding="utf-8", newline="\n") as f:
        f.write("structure\tsize\tlocator\tkind\tpointer\n")
        for r in out_rows:
            f.write("\t".join(r) + "\n")
    if len(out.read_text(encoding="utf-8").splitlines()) - 1 != len(ROWS):
        die("row count of the written file differs")
    kinds = {k: sum(1 for r in out_rows if r[3] == k) for k in (F, P)}
    print(f"locators: {len(out_rows)} rows; kind {kinds}; sized {sum(1 for r in out_rows if r[1])}; "
          f"list structures covered {len(structures & claimed)}/{len(structures)}")


if __name__ == "__main__":
    main()
