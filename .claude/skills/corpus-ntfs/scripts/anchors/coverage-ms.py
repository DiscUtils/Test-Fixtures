#!/usr/bin/env python3
"""Which structures of libfsntfs' tables have a Microsoft description: coverage-ms.tsv.

Usage: python coverage-ms.py <src-root> <repo-root> <out.tsv>
Columns: structure (a group of spec-libfsntfs.tsv), ms (fully|partly|not), pointer (<source>:<file>:<line>, found
by searching the text; '-' when there is nothing), note. The judgements are the table below; the script checks that
every structure of the list has exactly one judgement and every pointer text exists. Exit non-zero otherwise.
'fully' = the layout or value set is published by Microsoft; 'partly' = some fields, values or the purpose only;
'not' = nothing found in win32 DevNotes, ms-fscc, ms-dtyp, ms-xca, ms-efsr, windows-driver-docs-ddi or the saved
web pages (a search by name, not a proof of absence). Python 3.9+, stdlib only.
"""
import re
import sys
from pathlib import Path

N = "win32:desktop-src/DevNotes/"
D = {"win32": "win32/bc82a65f74ef2c4f2f44a3d7db5f7cfebfdc3583", "ms-fscc": "ms-fscc/251121", "ms-dtyp": "ms-dtyp/42.0",
     "ms-xca": "ms-xca/240423", "windows-driver-docs-ddi": "windows-driver-docs-ddi/7515063cea4c9e98db6a92986c5b4ddb0463fd16"}
DDI = "windows-driver-docs-ddi:wdk-ddi-src/content/ntifs/ns-ntifs-_file_provider_external_info_v1.md"
FS = "ms-fscc:ms-fscc.txt"
HOW = "web:ntfs-how-works.txt"
# structure: (ms, file, regex, note)
J = {
    "Versions": ("partly", N + "attribute-list-entry.md", r"version 3 and minor", "DevNotes pages are for 3.0/3.1 only"),
    "The metadata files": ("partly", FS, r"^## 5\.3 ", "names only; record numbers in master-file-table.md and web:ntfs-how-works.txt"),
    "The metadata files (2)": ("partly", FS, r"^\\\$Extend\\\$ObjId \|", "$Extend names only"),
    "The volume header": ("partly", HOW, r"^BPB and Extended BPB Fields on NTFS", "BPB fields in a TechNet page; none in DevNotes/fscc"),
    "The volume header (2)": ("partly", HOW, r"^Sectors Per Cluster", "the encodings of large cluster sizes are not given"),
    "Media descriptor": ("partly", HOW, r"Media Descriptor\. Provides", "values F8/F0, not the bit meanings"),
    "The boot loader": ("partly", HOW, r"^Bootstrap code", "placement only"),
    "MFT entry header": ("partly", N + "file-record-segment-header.md", r"Reserved1;", "LSN, link count, sizes, next id, record number are Reserved or absent"),
    "MFT entry flags": ("partly", N + "file-record-segment-header.md", r"FILE_RECORD_SEGMENT_IN_USE\*\*|IN\\_USE", "two flags only"),
    "The file reference": ("fully", N + "mft-segment-reference.md", r"SegmentNumberLowPart;", ""),
    "The fix-up values": ("fully", N + "multi-sector-header.md", r"update sequence array consists", "DevNotes says the size member is in bytes"),
    "MFT attribute header": ("fully", N + "attribute-record-header.md", r"typedef struct _ATTRIBUTE_RECORD_HEADER", ""),
    "MFT attribute data flags": ("partly", N + "attribute-record-header.md", r"COMPRESSION\\_MASK\*\*", "mask, sparse, encrypted; not the compression method value"),
    "Resident MFT attribute": ("partly", N + "attribute-record-header.md", r"ValueLength;", "indexed flag is Reserved"),
    "Non-resident MFT attribute": ("partly", N + "attribute-record-header.md", r"MappingPairsOffset;", "compression unit size is inside Reserved[6]"),
    "Attribute name": ("fully", N + "attribute-record-header.md", r"\*\*NameOffset\*\*", ""),
    "Data runs": ("fully", N + "attribute-record-header.md", r"mapping pairs array is stored", "decoding algorithm"),
    "The attribute types": ("partly", FS, r"^## 5\.2 ", "all names; numeric codes only for 11 of them (DevNotes)"),
    "The standard information attribute": ("partly", N + "standard-information.md", r"Reserved\[0x30\]", "only OwnerId and SecurityId; first 0x30 bytes Reserved; later fields absent"),
    "The attribute list entry header": ("fully", N + "attribute-list-entry.md", r"typedef struct _ATTRIBUTE_LIST_ENTRY", ""),
    "The file name attribute": ("partly", N + "file-name.md", r"Reserved\[0x38\]", "times, sizes, file attributes are Reserved"),
    "Namespace": ("partly", N + "file-name.md", r"FILE\\_NAME\\_DOS", "NTFS and DOS bits only"),
    "The object identifier attribute": ("partly", FS, r"^#### 2\.1\.3\.1 ", "FILE_OBJECTID_BUFFER (FSCTL buffer), not named as the attribute"),
    "The volume name attribute": ("partly", N + "attribute-record-header.md", r"The volume label\. Present", "purpose only"),
    "The volume information attribute": ("partly", FS, r"^\$VOLUME_INFORMATION \|", "purpose only; no layout"),
    "Volume flags": ("not", "-", "", "dirty flag mentioned for $Volume, no bit values"),
    "The (HPFS) extended attribute information": ("partly", FS, r"^\$EA_INFORMATION \|", "name only"),
    "The (HPFS) extended attribute": ("partly", FS, r"^### 2\.4\.16 ", "FILE_FULL_EA_INFORMATION; on-disk form not stated"),
    "UNITATTR extended attribute value data": ("not", "-", "", ""),
    "The logged utility stream attribute": ("partly", FS, r"^\$LOGGED_UTILITY_STREAM \|", "name; $EFS content in ms-efsr 2.2.2; $TXF_DATA name only"),
    "The attribute types (2)": ("not", "-", "", "$AttrDef entry layout; only its purpose (web:ntfs-how-works.txt)"),
    "Common used indexes": ("partly", FS, r"^## 5\.4 ", "index stream names only"),
    "The index root header": ("not", "-", "", ""),
    "Collation type": ("not", "-", "", ""),
    "The index entry header": ("not", "-", "", "index block header"),
    "The index node header": ("not", "-", "", ""),
    "The index node flags": ("not", "-", "", ""),
    "The index value": ("not", "-", "", ""),
    "The index value flags": ("not", "-", "", ""),
    "Block based storage": ("fully", "ms-xca:ms-xca.txt", r"^## 2\.5 LZNT1", "LZNT1 chunk header"),
    "Block based storage (2)": ("fully", "ms-xca:ms-xca.txt", r"^## 2\.5 LZNT1", ""),
    "Windows Overlay Filter (WOF) compressed data": ("not", "-", "", "chunk offset table of the WofCompressedData stream"),
    "The reparse point": ("fully", FS, r"^#### 2\.1\.2\.2 ", ""),
    "Reparse point tag": ("fully", FS, r"^#### 2\.1\.2\.1 ", ""),
    "Predefined reparse point tag values": ("fully", FS, r"^IO_REPARSE_TAG_MOUNT_POINT ", "compare the two value sets"),
    "Reparse point tag flags": ("fully", FS, r"^M \(1 bit\)", ""),
    "Junction or mount point reparse data": ("fully", FS, r"^#### 2\.1\.2\.5 ", ""),
    "Symbolic link reparse data": ("fully", FS, r"^#### 2\.1\.2\.4 ", ""),
    "Symbolic link flags": ("fully", FS, r"^SYMLINK_FLAG_RELATIVE ", ""),
    "Windows Overlay Filter (WOF) reparse data": ("partly", DDI, r"FILE_PROVIDER_COMPRESSION_XPRESS4K", "API structures, not the reparse data"),
    "Windows Overlay Filter (WOF) compression method": ("partly", DDI, r"FILE_PROVIDER_COMPRESSION_XPRESS4K", "API constants; numeric values not shown on the page"),
    "Windows Container Isolation (WCI) reparse data": ("not", "-", "", "tag only"),
    "Access control": ("partly", "ms-dtyp:ms-dtyp.txt", r"^2\.4\.6 SECURITY_DESCRIPTOR|^#+ 2\.4\.6 ", "descriptor format; where NTFS stores it is not given"),
    "The security descriptor hash index value": ("not", "-", "", "stream name $SDH only"),
    "The security descriptor identifier index value": ("not", "-", "", "stream name $SII only"),
    "Security descriptor ($SDS) data stream": ("not", "-", "", "entry header; the descriptor itself is ms-dtyp"),
    "$ObjID:$O": ("partly", FS, r"^#### 2\.1\.3\.1 ", "the four GUIDs; index entry layout not given"),
    "Log File service restart page header": ("not", "-", "", "only the multi-sector header (DevNotes)"),
    "Notes": ("not", "-", "", "LFS record header"),
    "USN change journal metadata": ("not", "-", "", "$Max stream"),
    "USN change journal entry": ("fully", FS, r"^#### 2\.3\.62\.2 USN_RECORD_V2", ""),
    "Update reason flags": ("fully", FS, r"USN_REASON_DATA_OVERWRITE", ""),
    "Update source flags": ("fully", FS, r"USN_SOURCE_DATA_MANAGEMENT", ""),
    "Alternate data streams": ("partly", FS, r"^## 5\.6 ", "a different subset of stream names"),
    "Resource manager repair configuration information": ("not", "-", "", ""),
    "TxF Old Page Stream (TOPS) metadata": ("partly", FS, r"^\\\$Extend\\\$Tops \|", "purpose only"),
    "Transactional data logged utility stream attribute": ("partly", FS, r"^\$TXF_DATA \|", "name only"),
    "File attribute flags": ("fully", FS, r"^## 2\.6 File Attributes", "not the index-view / directory bits kept in $FILE_NAME"),
    "NTFS reserved file names": ("partly", FS, r"^## 5\.3 ", "names only"),
}


def main():
    if len(sys.argv) != 4:
        sys.exit("usage: coverage-ms.py <src-root> <repo-root> <out.tsv>")
    src, repo, out = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
    listing = (repo / ".corpus-work/ntfs/lists/on-disk/spec-libfsntfs.tsv").read_text(encoding="utf-8").splitlines()[1:]
    groups = list(dict.fromkeys(l.split("\t")[1] for l in listing))
    missing, extra = [g for g in groups if g not in J], [g for g in J if g not in groups]
    if missing or extra or not groups:
        sys.exit("coverage-ms: no judgement for %s; judgement without structure %s" % (missing, extra))
    rows, count = [], {"fully": 0, "partly": 0, "not": 0}
    for g in groups:
        ms, f, rx, note = J[g]
        ptr = "-"
        if f != "-":
            source, rel = f.split(":", 1)
            path = repo / ".corpus-work/ntfs/web" / rel if source == "web" else src / D[source] / rel
            for i, line in enumerate(path.read_text(encoding="utf-8-sig").split("\n")):
                if re.search(rx, line):
                    ptr = "%s:%d" % (f, i + 1)
                    break
            else:
                sys.exit("coverage-ms: %s: %r not in %s" % (g, rx, path))
        count[ms] += 1
        rows.append("\t".join((g, ms, ptr, note)))
    out.write_text("structure\tms\tpointer\tnote\n" + "\n".join(rows) + "\n", encoding="utf-8", newline="\n")
    print("coverage-ms: %d structures: %s" % (len(rows), ", ".join("%s %d" % kv for kv in count.items())))


if __name__ == "__main__":
    main()
