#!/usr/bin/env python3
"""exFAT specification anchor lists (layout tables, defined values, rule sentences).

Usage:
    python spec_layout.py [--src-root DIR] [--out-dir DIR]

Needs Python 3.9+, stdlib only. --src-root defaults to $CORPUS_SRC or $HOME/.cache/corpus-src;
--out-dir defaults to .corpus-work/exfat/lists under the current directory (the repository root).
Reads <src-root>/exfat-spec/bc82a65f/exfat-specification.md and writes
  <out-dir>/on-disk/spec-layout.tsv   one row per structure-table row (value OFFSET:SIZE in bytes;
                                      b<bit>:<bits> for bit tables; sectors for Tables 3 and 12)
  <out-dir>/on-disk/spec-values.tsv   every defined value (hand-listed here, each tied to a line found
                                      by pattern; a pattern that does not match fails the run)
  <out-dir>/invariant/spec-rules.tsv  one row per sentence with shall/should/may/must (any case);
                                      value = the keyword(s). Tables 1 term definitions and the
                                      change history (Table 39) are left out.
This is a document source: there is NO --at-tag run.
Self-checks: layout row count against a second scan of the raw text; rule keyword occurrences against a
plain scan of the text; the recommended up-case table's checksum against the stated E619D30Dh.
Exit 1 on any missing table, pattern or mismatch; nothing is written then.
"""
import argparse
import html
import os
import re
import sys
from pathlib import Path

SRC = "exfat-spec"
REL = "exfat-specification.md"

# table number -> (item, layout kind)
TABLES = {
    3: ("VolumeStructure", "sector"), 4: ("MainBootSector", "byte"), 5: ("VolumeFlags", "bit"),
    6: ("ExtendedBootSector", "byte"), 7: ("OemParameters", "byte"), 8: ("GenericParameters", "byte"),
    9: ("NullParameters", "byte"), 10: ("FlashParameters", "byte"), 11: ("FileAllocationTable", "byte"),
    12: ("ClusterHeap", "sector"), 13: ("Directory", "byte"), 14: ("GenericDirectoryEntry", "byte"),
    15: ("EntryType", "bit"), 16: ("GenericPrimaryDirectoryEntry", "byte"), 17: ("GeneralPrimaryFlags", "bit"),
    18: ("GenericSecondaryDirectoryEntry", "byte"), 19: ("GeneralSecondaryFlags", "bit"),
    20: ("AllocationBitmapDirectoryEntry", "byte"), 21: ("BitmapFlags", "bit"), 22: ("AllocationBitmap", "bit"),
    23: ("UpcaseTableDirectoryEntry", "byte"), 26: ("VolumeLabelDirectoryEntry", "byte"),
    27: ("FileDirectoryEntry", "byte"), 28: ("FileAttributes", "bit"), 29: ("Timestamp", "bit"),
    30: ("UtcOffset", "bit"), 32: ("VolumeGuidDirectoryEntry", "byte"), 33: ("StreamExtensionDirectoryEntry", "byte"),
    34: ("FileNameDirectoryEntry", "byte"), 36: ("VendorExtensionDirectoryEntry", "byte"),
    37: ("VendorAllocationDirectoryEntry", "byte"), 38: ("Guid", "byte"),
}
TEXFAT_ROWS = {("VolumeStructure", "Second FAT")}


class Fail(Exception):
    pass


def clean(s):
    s = re.sub(r"<sup>(.*?)</sup>(?=[A-Za-z])", r"^\1 ", s)
    s = re.sub(r"<sup>(.*?)</sup>- ", r"^\1 - ", s)
    s = re.sub(r"<sup>(.*?)</sup>", r"^\1", s)
    s = re.sub(r"<[^>]+>", " ", s)
    s = html.unescape(s)
    s = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", s)
    s = s.replace("\\[", "[").replace("\\]", "]").replace("\\*", "*").replace("**", "")
    s = s.replace("\u2013", "-").replace("\u2014", "-").replace("\u201c", '"').replace("\u201d", '"').replace("\u2019", "'")
    s = re.sub(r"\s+", " ", s).strip()
    s = re.sub(r" ([,.;:)])", r"\1", s).replace("( ", "(")
    return s


def sections(lines):
    out, cur = [], "(front)"
    for l in lines:
        m = re.match(r"^#{2,}\s+(\d+(?:\.\d+)*)\s", l)
        if m:
            cur = m.group(1)
        out.append(cur)
    return out


def tables(lines):
    """table number -> list of (line, cells)."""
    res, num, i = {}, None, 0
    while i < len(lines):
        l = lines[i]
        m = re.match(r"^\*\*Table (\d+) ", l)
        if m:
            num = int(m.group(1))
        if num is not None and l.startswith("<table"):
            rows, cells, buf, ln = [], None, None, 0
            while "</table>" not in lines[i]:
                s = lines[i]
                if s.startswith("<tr"):
                    cells, ln = [], i + 1
                elif s.startswith("</tr>"):
                    rows.append((ln, cells))
                elif buf is not None or re.match(r"<t[hd]\b", s):
                    buf = (buf or "") + " " + s
                    if re.search(r"</t[hd]>", s):
                        cells.append(clean(buf))
                        buf = None
                i += 1
            res[num], num = rows, None
        elif num is not None and l.startswith("|"):
            rows = []
            while i < len(lines) and lines[i].startswith("|"):
                if not re.match(r"^\|[-:| ]+\|\s*$", lines[i]):
                    rows.append((i + 1, [clean(c) for c in lines[i].strip().strip("|").split("|")]))
                i += 1
            res[num], num = rows, None
            continue
        i += 1
    return res


def layout(lines, sec, tabs):
    rows = []
    for num, (item, kind) in TABLES.items():
        if num not in tabs:
            raise Fail(f"Table {num} not found")
        n = 0
        for ln, c in tabs[num]:
            if len(c) < 4 or c[0] in ("Field Name", "Sub-region Name"):
                continue
            name, off, size, comment = c[0], c[1], c[2], c[3]
            if not off and not size:
                continue  # region heading row
            if name.replace(" ", "") == "...":
                continue  # ellipsis row
            notes = [f"section {sec[ln - 1]}", f"Table {num}"]
            if not (off.isdigit() and size.isdigit()):
                notes.append("expression")
            if kind == "sector":
                notes.append("sectors")
            if (item, name) in TEXFAT_ROWS:
                notes.append("texfat")
            notes.append(comment)
            value = (f"b{off}:{size}" if kind == "bit" else f"{off}:{size}")
            rows.append((item, name, value, ln, "; ".join(notes)))
            n += 1
        if not n:
            raise Fail(f"Table {num}: no rows")
    # second count: <tr> rows (or pipe rows) after each caption, minus header/heading/ellipsis rows
    second, num, depth_rows, i = 0, None, None, 0
    for num in TABLES:
        start = next((k for k, l in enumerate(lines) if l.startswith(f"**Table {num} ")), None)
        if start is None:
            raise Fail(f"caption of Table {num} not found")
        end = next(k for k in range(start, len(lines)) if "</table>" in lines[k])
        block = "\n".join(lines[start:end])
        for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", block, re.S):
            tds = [clean(x) for x in re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)]
            if tds and (tds[1] or tds[2]) and tds[0].replace(" ", "") != "...":
                second += 1
    if second != len(rows):
        raise Fail(f"layout self-check: {len(rows)} rows, second scan {second}")
    return rows, second


def values(lines, sec, tabs):
    rows = []

    def find(pat, section=None, after=0):
        for k in range(after, len(lines)):
            if (section is None or sec[k] == section) and re.search(pat, lines[k]):
                return k + 1
        raise Fail(f"value pattern not found: {pat!r} in section {section}")

    def v(item, group, value, pat, section, note=""):
        ln = find(pat, section)
        notes = f"section {sec[ln - 1]}" + (f"; {note}" if note else "")
        rows.append((item, group, value, ln, notes))

    # boot sector fields
    v("MainBootSector", "JumpBoot", "EB 76 90", r"EBh 76h 90h", "3.1.1")
    v("MainBootSector", "FileSystemName", '"EXFAT   "', r"three trailing white spaces", "3.1.2")
    v("MainBootSector", "MustBeZero", "0", r"valid value for this field is 0", "3.1.3")
    v("MainBootSector", "VolumeLength.min", "2^20/2^BytesPerSectorShift", r"At least 2<sup>20", "3.1.5", "limit, sectors; 1MB")
    v("MainBootSector", "VolumeLength.max", "2^64-1", r"At most 2<sup>64", "3.1.5", "limit, sectors")
    v("MainBootSector", "FatOffset.min", "24", r"At least 24", "3.1.6", "limit, sectors")
    v("MainBootSector", "FatOffset.max", "ClusterHeapOffset-(FatLength*NumberOfFats)", r"At most ClusterHeapOffset", "3.1.6", "limit")
    v("MainBootSector", "FatLength.min", "ceil((ClusterCount+2)*4/2^BytesPerSectorShift)", r"At least \(ClusterCount", "3.1.7", "limit")
    v("MainBootSector", "FatLength.max", "floor((ClusterHeapOffset-FatOffset)/NumberOfFats)", r"At most \(ClusterHeapOffset", "3.1.7", "limit")
    v("MainBootSector", "ClusterHeapOffset.min", "FatOffset+FatLength*NumberOfFats", r"At least FatOffset", "3.1.8", "limit")
    v("MainBootSector", "ClusterHeapOffset.max", "min(2^32-1, VolumeLength-ClusterCount*2^SectorsPerClusterShift)", r"At most 2<sup>32", "3.1.8", "limit")
    v("MainBootSector", "ClusterCount", "min(floor((VolumeLength-ClusterHeapOffset)/2^SectorsPerClusterShift), 2^32-11)", r"lesser of the following", "3.1.9", "limit")
    v("MainBootSector", "ClusterCount.recommended-max", "2^24-2", r"2<sup>24", "3.1.9", "should; recommended limit")
    v("MainBootSector", "FirstClusterOfRootDirectory.min", "2", r"At least 2, the index", "3.1.10", "limit")
    v("MainBootSector", "FirstClusterOfRootDirectory.max", "ClusterCount+1", r"At most ClusterCount", "3.1.10", "limit")
    v("MainBootSector", "FileSystemRevision.min", "1.00", r"At least 0 for the low-order", "3.1.12", "limit; major.minor")
    v("MainBootSector", "FileSystemRevision.max", "99.99", r"At most 99 for the low-order", "3.1.12", "limit; major.minor")
    v("VolumeFlags", "ActiveFat", "0", r"- 0, which means the First FAT", "3.1.13.1", "first FAT and bitmap active")
    v("VolumeFlags", "ActiveFat", "1", r"- 1, which means the Second FAT", "3.1.13.1", "texfat; second FAT and bitmap active")
    v("VolumeFlags", "VolumeDirty", "0", r"- 0, which means the volume is probably", "3.1.13.2", "consistent")
    v("VolumeFlags", "VolumeDirty", "1", r"- 1, which means the volume is probably", "3.1.13.2", "inconsistent")
    v("VolumeFlags", "MediaFailure", "0", r"- 0, which means the hosting media", "3.1.13.3", "no failures")
    v("VolumeFlags", "MediaFailure", "1", r"- 1, which means the hosting media", "3.1.13.3", "failures reported")
    v("VolumeFlags", "ClearToZero", "0", r"- 0, which does not have", "3.1.13.4")
    v("VolumeFlags", "ClearToZero", "1", r"- 1, which means implementations shall clear", "3.1.13.4")
    v("MainBootSector", "BytesPerSectorShift.min", "9", r"At least 9", "3.1.14", "limit; 512 bytes")
    v("MainBootSector", "BytesPerSectorShift.max", "12", r"At most 12", "3.1.14", "limit; 4096 bytes")
    v("MainBootSector", "SectorsPerClusterShift.min", "0", r"At least 0 \(1 sector", "3.1.15", "limit")
    v("MainBootSector", "SectorsPerClusterShift.max", "25-BytesPerSectorShift", r"At most 25", "3.1.15", "limit; 32MB clusters")
    v("MainBootSector", "NumberOfFats", "1", r"- 1, which indicates the volume", "3.1.16")
    v("MainBootSector", "NumberOfFats", "2", r"- 2, which indicates the volume", "3.1.16", "texfat")
    v("MainBootSector", "DriveSelect", "any", r"All possible values", "3.1.17", "80h commonly seen")
    v("MainBootSector", "PercentInUse", "0..100", r"Between 0 and 100", "3.1.18", "limit; rounded down")
    v("MainBootSector", "PercentInUse", "FFh", r"Exactly FFh", "3.1.18", "not available")
    v("MainBootSector", "BootSignature", "AA55h", r"AA55h", "3.1.20")
    v("ExtendedBootSector", "ExtendedBootSignature", "AA550000h", r"AA550000h", "3.2.2")
    v("OemParameters", "ParametersCount", "10", r"contains ten parameters", "3.3", "48 bytes each")
    v("OemParameters", "ParametersGuid.Null", "{00000000-0000-0000-0000-000000000000}", r"\{00000000-", "3.3.3.1", "Null Parameters type")
    v("OemParameters", "ParametersGuid.Flash", "{0A0C7E46-3399-4021-90C8-FA6D389C4BA2}", r"0A0C7E46", "3.3.4.1", "Flash Parameters type")
    v("BootChecksum", "SkippedBytes", "106,107,112", r"Index == 106", "3.4", "VolumeFlags and PercentInUse; over 11 sectors")
    # FAT
    v("FatEntry", "FatEntry[0]", "FFFFFFF8h", r"should be F8h", "4.1.1", "low byte = media type F8h (should), other bytes FFh")
    v("FatEntry", "FatEntry[1]", "FFFFFFFFh", r"valid value for this field is FFFFFFFFh", "4.1.2")
    v("FatEntry", "next", "2..ClusterCount+1", r"Between 2 and ClusterCount", "4.1.3", "shall not point backwards in its chain")
    v("FatEntry", "bad", "FFFFFFF7h", r"Exactly FFFFFFF7h", "4.1.3")
    v("FatEntry", "end-of-chain", "FFFFFFFFh", r"Exactly FFFFFFFFh", "4.1.3")
    # entry type
    v("EntryType", "EndOfDirectory", "00h", r"- 00h, which is an end-of-directory", "6.2.1")
    v("EntryType", "Unused", "01h..7Fh", r"Between 01h and 7Fh", "6.2.1")
    v("EntryType", "InUse", "81h..FFh", r"Between 81h and FFh", "6.2.1")
    v("EntryType", "Invalid", "80h", r"value 80h is invalid", "6.2.1")
    v("EntryType", "TypeImportance", "0", r"- 0, which means the given directory entry is critical", "6.2.1.2", "critical")
    v("EntryType", "TypeImportance", "1", r"- 1, which means the given directory entry is benign", "6.2.1.2", "benign")
    v("EntryType", "TypeCategory", "0", r"- 0, which means the given directory entry is primary", "6.2.1.3", "primary")
    v("EntryType", "TypeCategory", "1", r"- 1, which means the given directory entry is secondary", "6.2.1.3", "secondary")
    v("EntryType", "InUseBit", "0", r"- 0, which means the given directory entry is not in use", "6.2.1.4")
    v("EntryType", "InUseBit", "1", r"- 1, which means the given directory entry is in use", "6.2.1.4")
    v("GenericDirectoryEntry", "FirstCluster", "0 or 2..ClusterCount+1", r"Exactly 0, which means no cluster", "6.2.2", "limit")
    v("GenericDirectoryEntry", "DataLength.max", "ClusterCount*2^SectorsPerClusterShift*2^BytesPerSectorShift", r"At most ClusterCount \\\*", "6.2.3", "limit; 0 if FirstCluster is 0")
    v("GenericPrimaryDirectoryEntry", "SecondaryCount", "0..255", r"At most 255, which means the next", "6.3.2", "limit")
    v("GeneralPrimaryFlags", "AllocationPossible", "0", r"- 0, which means an associated allocation", "6.3.4.1")
    v("GeneralPrimaryFlags", "AllocationPossible", "1", r"- 1, which means an associated allocation", "6.3.4.1")
    v("GeneralPrimaryFlags", "NoFatChain", "0", r"- 0, which means the corresponding FAT", "6.3.4.2", "FAT chain valid")
    v("GeneralPrimaryFlags", "NoFatChain", "1", r"- 1, which means the associated allocation is one", "6.3.4.2", "contiguous; FAT not used")
    # entry types: type byte from the importance/category/code stated in section 7
    types = [("AllocationBitmap", 3 - 2, 0, 0, "7.1.1.1"), ("UpcaseTable", 2, 0, 0, "7.2.1.1"),
             ("VolumeLabel", 3, 0, 0, "7.3.1.1"), ("File", 5, 0, 0, "7.4.1.1"),
             ("VolumeGuid", 0, 1, 0, "7.5.1.1"), ("StreamExtension", 0, 0, 1, "7.6.1.1"),
             ("FileName", 1, 0, 1, "7.7.1.1"), ("VendorExtension", 0, 1, 1, "7.8.1.1"),
             ("VendorAllocation", 1, 1, 1, "7.9.1.1")]
    for name, code, imp, cat, s in types:
        ln = find(r"valid value for this field is %d\." % code, s)
        byte = 0x80 | cat << 6 | imp << 5 | code
        rows.append(("EntryTypeByte", name, "%02Xh" % byte, ln,
                     f"section {s}; TypeCode {code}, TypeImportance {imp}, TypeCategory {cat}, InUse 1"))
    v("EntryTypeByte", "TexFATPadding", "A1h", r"its type code is 1 and its type importance is 1", "7.10",
      "texfat; TypeCode 1, TypeImportance 1, category primary (benign primary), InUse 1")
    v("BitmapFlags", "BitmapIdentifier", "0", r"- 0, which means the given directory entry describes the First", "7.1.2.1")
    v("BitmapFlags", "BitmapIdentifier", "1", r"- 1, which means the given directory entry describes the Second", "7.1.2.1", "texfat")
    v("AllocationBitmap", "BitmapEntry", "0", r"- 0, which describes the corresponding", "7.1.5.1", "available")
    v("AllocationBitmap", "BitmapEntry", "1", r"- 1, which describes the corresponding", "7.1.5.1", "not available")
    v("UpcaseTable", "TableChecksum.recommended", "E619D30Dh", r"E619D30Dh", "7.2.5.1")
    v("UpcaseTable", "IdentityMarker", "FFFFh", r"FFFFh, 0061h", "7.2.5", "compression: FFFFh followed by count of identity mappings")
    v("VolumeLabelDirectoryEntry", "CharacterCount", "0..11", r"At most 11", "7.3.2", "limit")
    v("Timestamp", "DoubleSeconds", "0..29", r"- 29, which represents", "7.4.8.1", "limit")
    v("Timestamp", "Minute", "0..59", r"- 59, which represents", "7.4.8.2", "limit")
    v("Timestamp", "Hour", "0..23", r"- 23, which represents", "7.4.8.3", "limit")
    v("Timestamp", "Day", "1..last-day-of-month", r"last day of the given month", "7.4.8.4", "limit")
    v("Timestamp", "Month", "1..12", r"At most 12, which represents", "7.4.8.5", "limit")
    v("Timestamp", "Year", "1980+0..127", r"1980", "7.4.8.6", "7-bit offset from 1980")
    v("Timestamp", "10msIncrement", "0..199", r"At most 199", "7.4.9", "limit")
    v("UtcOffset", "OffsetValid", "0", r"- 0, which means the contents of the OffsetFromUtc", "7.4.10.2", "OffsetFromUtc shall be 00h")
    v("UtcOffset", "OffsetValid", "1", r"- 1, which means the contents of the OffsetFromUtc", "7.4.10.2")
    n31 = 0
    for ln, c in tabs.get(31, []):
        if len(c) == 3 and re.match(r"^[0-9A-F]{2}h$", c[0]):
            rows.append(("UtcOffset", "OffsetFromUtc", c[0], ln, f"section {sec[ln-1]}; {c[1]}; {c[2]}"))
            n31 += 1
    if n31 != 7:
        raise Fail(f"Table 31: {n31} values, expected 7")
    v("VolumeGuidDirectoryEntry", "VolumeGuid.invalid", "{00000000-0000-0000-0000-000000000000}", r"except the null GUID", "7.5.5")
    v("StreamExtensionDirectoryEntry", "NameLength", "1..255", r"At most 255, which is the longest", "7.6.3", "limit")
    v("StreamExtensionDirectoryEntry", "ValidDataLength", "0..DataLength", r"At most DataLength", "7.6.5", "limit; directory: equals DataLength")
    v("StreamExtensionDirectoryEntry", "DataLength.directory-max", "256MB", r"maximum value for this field is 256MB", "7.6.7", "limit")
    v("FileNameDirectoryEntry", "FileName.unused", "0000h", r"unused characters of FileName", "7.7.3", "should")
    v("VendorExtensionDirectoryEntry", "VendorGuid.invalid", "{00000000-0000-0000-0000-000000000000}", r"except the null GUID", "7.8.3")
    v("VendorAllocationDirectoryEntry", "VendorGuid.invalid", "{00000000-0000-0000-0000-000000000000}", r"except the null GUID", "7.9.3")
    # invalid name characters
    codes = []
    for ln, c in tabs.get(35, []):
        for i in range(0, len(c) - 1, 2):
            m = re.match(r"^([0-9A-F]{4})h$", c[i])
            if m:
                codes.append(m.group(1))
                rows.append(("InvalidFileNameCharacter", c[i + 1], m.group(1) + "h", ln, "section 7.7.3; Table 35"))
    if len(codes) != 41:
        raise Fail(f"Table 35: {len(codes)} codes, expected 32 controls + 9")
    # up-case tables
    t24 = [(ln, c) for ln, c in tabs.get(24, []) if c and re.match(r"^[0-9A-F]{4}h$", c[0])]
    first = [x for _, c in t24 for x in c[1:]]
    if len(first) != 128:
        raise Fail(f"Table 24: {len(first)} entries")
    rows.append(("UpcaseTable", "Mandatory128", "128 entries", t24[0][0],
                 "section 7.2.5; Table 24; identity except 0061h-007Ah map to 0041h-005Ah"))
    for i, x in enumerate(first):
        want = i - 32 if 0x61 <= i <= 0x7A else i
        if int(x[:-1], 16) != want:
            raise Fail(f"Table 24 entry {i:04X}: {x}")
    t25 = [(ln, c) for ln, c in tabs.get(25, []) if c and re.match(r"^[0-9A-F]{4}h$", c[0])]
    words = [int(x[:-1], 16) for _, c in t25 for x in c[1:] if x]
    ck = 0
    for b in b"".join(w.to_bytes(2, "little") for w in words):
        ck = ((ck & 1) << 31 | ck >> 1) + b & 0xFFFFFFFF
    if ck != 0xE619D30D:
        raise Fail(f"Table 25 checksum {ck:08X} over {len(words)} words, stated E619D30D")
    rows.append(("UpcaseTable", "Recommended", f"{len(words)} words ({2*len(words)} bytes)", t25[0][0],
                 "section 7.2.5.1; Table 25; compressed; TableChecksum E619D30Dh recomputed and agrees"))
    # limits of section 9 and partition table
    v("Limits", "SectorSize", "512..4096", r"lower limit: 512 bytes", "9.1", "limit, bytes")
    v("Limits", "ClusterSize", "1 sector..32MB", r"lower limit: 1 sector", "9.2", "limit")
    v("Limits", "ClusterHeap.min", "2+NumberOfFats", r"lower limit is: 2", "9.3", "limit, clusters")
    v("Limits", "ClusterHeap.max", "2^32-11", r"upper limit: 2<sup>32", "9.3", "limit, clusters")
    v("Limits", "Volume.recommended-max", "ClusterHeapOffset+(2^24-2)*2^SectorsPerClusterShift", r"recommended upper limit", "9.4", "limit, sectors")
    v("Limits", "DirectorySize", "0..256MB", r"lower limit: 0 bytes", "9.5", "limit, bytes")
    v("Limits", "DirectoryEntries.max", "8388608", r"8,388,608", "9.5", "limit, entries")
    v("Limits", "FilesPerDirectory.max", "2796202", r"2,796,202", "9.5", "limit, files")
    v("PartitionTable", "MBRType", "07h", r"partition type 07h", "10.2", "should")
    v("PartitionTable", "GPTTypeGuid", "{EBD0A0A2-B9E5-4433-87C0-68B6B72699C7}", r"EBD0A0A2", "10.2", "should")
    return rows


KEY = re.compile(r"\b(shall not|should not|may not|must not|shall|should|may|must)\b", re.I)


def blocks(lines):
    """Yield (start line, text) of paragraphs, list items and table cells; code fences and Table 39 skipped."""
    cur, start, code, i = [], 0, False, 0
    hist = next(k for k, l in enumerate(lines) if l.startswith("**Table 39 "))

    def flush():
        nonlocal cur
        if cur:
            t = clean(" ".join(cur))
            cur = []
            if t:
                return (start, t)
        return None

    for i, l in enumerate(lines[:hist]):
        s = l.strip()
        if s.startswith("```"):
            code = not code
            continue
        if code:
            continue
        boundary = (not s or s.startswith(("#", "|", "<div", "**Table", "**Figure", "---"))
                    or re.match(r"^</?(table|thead|tbody|tr|ol|ul|td|th)\b[^>]*>$", s))
        newitem = re.match(r"^(>\s*)?([-*]|\d+\.)\s|^<(td|th|li|p)\b", s)
        if boundary or newitem:
            b = flush()
            if b:
                yield b
        if boundary:
            continue
        if not cur:
            start = i + 1
        cur.append(re.sub(r"^(>\s*)?(([-*]|\d+\.)\s+)?", "", s))
    b = flush()
    if b:
        yield b


def rules(lines, sec):
    rows, counter, found = [], {}, 0
    for ln, text in blocks(lines):
        for s in re.split(r'(?<=[.!?])\s+(?=[A-Z("{])', text):
            kws = [k.lower() for k in KEY.findall(s)]
            if not kws:
                continue
            if s.startswith("This specification uses the term"):
                found += len(kws)
                continue
            found += len(kws)
            section = sec[ln - 1]
            counter[section] = counter.get(section, 0) + 1
            value = ",".join(dict.fromkeys(kws))
            note = s + ("; texfat" if section == "7.10" else "")
            rows.append((f"{section}#{counter[section]}", section, value, ln, note))
    # second count: keywords in the raw text outside code fences and the history table
    hist = next(k for k, l in enumerate(lines) if l.startswith("**Table 39 "))
    raw = re.sub(r"```.*?```", "", "\n".join(lines[:hist]), flags=re.S)
    raw = re.sub(r"\]\([^)]*\)", "]", raw)
    raw = re.sub(r"<[^>]+>", " ", raw)
    raw = re.sub(r"\n\s*>?\s*", " ", raw)
    raw = raw.split("---", 2)[-1]
    second = len(KEY.findall(raw))
    if second != found:
        raise Fail(f"rules self-check: {found} keywords in sentences, {second} in plain scan")
    return rows, found


def write(path, rows, how):
    keys = [f"{a}|{b}|{c}" for a, b, c, _, _ in rows]
    dup = {k for k in keys if keys.count(k) > 1}
    if dup:
        raise Fail(f"duplicate keys in {path.name}: {sorted(dup)[:5]}")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as f:
        f.write("item\tgroup\tvalue\tkey\tref\thow\tnotes\n")
        for (a, b, c, ln, notes), k in zip(rows, keys):
            f.write("\t".join([a, b, c, k, f"{SRC}:{REL}:{ln}", how, notes.replace("\t", " ")]) + "\n")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--src-root", default=os.environ.get("CORPUS_SRC") or str(Path.home() / ".cache" / "corpus-src"))
    ap.add_argument("--out-dir", default=".corpus-work/exfat/lists")
    a = ap.parse_args()
    src = Path(a.src_root) / SRC / "bc82a65f" / REL
    try:
        lines = src.read_text(encoding="utf-8").split("\n")
        sec, tabs = sections(lines), tables(lines)
        lay, lay2 = layout(lines, sec, tabs)
        val = values(lines, sec, tabs)
        rul, kw = rules(lines, sec)
        out = Path(a.out_dir)
        write(out / "on-disk" / "spec-layout.tsv", lay, "table")
        write(out / "on-disk" / "spec-values.tsv", val, "table")
        write(out / "invariant" / "spec-rules.tsv", rul, "text")
    except (Fail, OSError, StopIteration) as e:
        print(f"error: {e!r}", file=sys.stderr)
        return 1
    print(f"ok: layout {len(lay)} (second scan {lay2}), values {len(val)}, rules {len(rul)} sentences "
          f"({kw} keywords, plain scan agrees); document source, no --at-tag")
    return 0


if __name__ == "__main__":
    sys.exit(main())
