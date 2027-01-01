#!/usr/bin/env python
"""Extract the values ISO 9660 and its extensions store on disk into lists/on-disk/values.tsv.

Run: python -I values.py [--src-root DIR] --out FILE [--at-tag NAME=TAG[,NAME=TAG]]
--src-root defaults to $CORPUS_SRC, else ~/.cache/corpus-src. Needs the cached sources of TAGS; a tag that is
not a cached folder is read with `git -C <src-root>/<name>/<pinned tag> show <tag>:<path>`.
Two kinds of row: #define lines harvested from headers (how=define), and literals (character constants in a
switch or assignment, numbers in the standard's tables) found by a pattern that must match (how=table).
At the pinned tags a missing file or pattern is an error; at another tag it gives a "not present" row.
Self-check: every signature the readers test (linux SIG, libisofs SUSP_SIG, NetBSD dispatch tables, libarchive
dispatch) and every harvested #define line is counted a second way and must be in the list.
"""
import argparse, os, re, subprocess, sys
from pathlib import Path

TAGS = {"linux": "v7.3", "libisofs": "release-1.5.8.pl02", "libarchive": "v3.8.12", "cdrkit": "1.1.11",
        "schilytools": "2024-03-21", "src": "netbsd-10-branch-867ccd5d", "ecma-119": "6th-edition"}
TREE = {"linux": "", "src": "netbsd:"}

ROCK_C, ROCK_H = "fs/isofs/rock.c", "fs/isofs/rock.h"
ISO_H = ("include/uapi/linux/iso_fs.h", "include/linux/iso_fs.h")
INODE = "fs/isofs/inode.c"
LR = "libisofs/rockridge.c"
LRR = "libisofs/rockridge_read.c"
LF = "libisofs/fs_image.c"
LE = "libisofs/eltorito.c"
LW = "libarchive/archive_write_set_format_iso9660.c"
LA = "libarchive/archive_read_support_format_iso9660.c"
CDR = "genisoimage/iso9660.h"
SCH = "mkisofs/iso9660.h"
NB = "usr.sbin/makefs/cd9660"
ECMA = "ECMA-119_6th_edition_december_2025.txt"

# (source, file(s), name regex, group, value filter)
DEFINES = [
    ("linux", ISO_H, r"ISO_VD_\w+$", "vd-type"),
    ("linux", ISO_H, r"(ISO|HS)_STANDARD_ID$", "standard-id"),
    ("linux", ROCK_H, r"TF_\w+$", "tf-flags"),
    ("linux", ROCK_H, r"RR_(PX|PN|SL|NM|CL|PL|RE|TF)$", "rr-entry-flags"),
    ("cdrkit", CDR, r"ISO_VD_\w+$", "vd-type"),
    ("cdrkit", CDR, r"(ISO_STANDARD_ID|EL_TORITO_ID)$", "standard-id"),
    ("cdrkit", CDR, r"EL_TORITO_ARCH_\w+$", "eltorito-platform"),
    ("cdrkit", CDR, r"EL_TORITO_(NOT_)?BOOTABLE$", "eltorito-boot-indicator"),
    ("cdrkit", CDR, r"EL_TORITO_MEDIA_\w+$", "eltorito-media"),
    ("cdrkit", CDR, r"ISO_(FILE|EXISTENCE|DIRECTORY|ASSOCIATED|RECORD|PROTECTION|DRESERVED\d|MULTIEXTENT)$", "file-flags"),
    ("cdrkit", CDR, r"ISO_(GS_\w+|O_\w+|G_\w+|W_\w+|BIT_\d+)$", "permissions"),
    ("cdrkit", CDR, r"XA_(?!SUBH)\w+$", "xa-attributes"),
    ("schilytools", SCH, r"ISO_VD_\w+$", "vd-type"),
    ("schilytools", SCH, r"(ISO_STANDARD_ID|EL_TORITO_ID)$", "standard-id"),
    ("schilytools", SCH, r"EL_TORITO_ARCH_\w+$", "eltorito-platform"),
    ("schilytools", SCH, r"EL_TORITO_(NOT_)?BOOTABLE$", "eltorito-boot-indicator"),
    ("schilytools", SCH, r"EL_TORITO_MEDIA_\w+$", "eltorito-media"),
    ("schilytools", SCH, r"EL_TORITO_SHDR_ID_\w+$", "eltorito-header-indicator"),
    ("schilytools", SCH, r"ISO_(FILE|EXISTENCE|DIRECTORY|ASSOCIATED|RECORD|PROTECTION|DRESERVED\d|MULTIEXTENT)$", "file-flags"),
    ("schilytools", SCH, r"ISO_(GS_\w+|O_\w+|G_\w+|W_\w+|BIT_\d+)$", "permissions"),
    ("schilytools", SCH, r"XA_(?!SUBH)\w+$", "xa-attributes"),
    ("schilytools", "mkisofs/rock.h", r"RR_FLAG_(PX|PN|SL|NM|CL|PL|RE|TF)$", "rr-entry-flags"),
    ("libarchive", LW, r"FILE_FLAG_\w+$", "file-flags"),
    ("libarchive", LW, r"BOOT_PLATFORM_\w+$", "eltorito-platform"),
    ("libarchive", LW, r"BOOT_MEDIA_\w+$", "eltorito-media"),
    ("libarchive", LW, r"TF_\w+$", "tf-flags"),
    ("libarchive", LW, r"RR_USE_\w+$", "rr-entry-flags"),
    ("src", "sys/fs/cd9660/iso.h", r"(ISO_VD_\w+)$", "vd-type"),
    ("src", "sys/fs/cd9660/iso.h", r"ISO_(STANDARD|ECMA)_ID$", "standard-id"),
    ("src", "sys/fs/cd9660/cd9660_rrip.h", r"ISO_SUSP_CFLAG_\w+$", "sl-nm-component-flags"),
    ("src", "sys/fs/cd9660/cd9660_rrip.h", r"ISO_SUSP_TSTAMP_\w+$", "tf-flags"),
    ("src", NB + "/cd9660_eltorito.h", r"ET_ID$", "standard-id"),
    ("src", NB + "/cd9660_eltorito.h", r"ET_SYS_\w+$", "eltorito-platform"),
    ("src", NB + "/cd9660_eltorito.h", r"ET_(NOT_)?BOOTABLE$", "eltorito-boot-indicator"),
    ("src", NB + "/cd9660_eltorito.h", r"ET_MEDIA_\w+$", "eltorito-media"),
    ("src", NB + "/cd9660_eltorito.h", r"ET_INDICATOR_\w+$", "eltorito-header-indicator"),
    ("src", "usr.sbin/makefs/cd9660.h", r"ISO_FLAG_\w+$", "file-flags"),
    ("src", NB + "/iso9660_rrip.h", r"SL_FLAGS_\w+$", "sl-component-flags"),
    ("src", NB + "/iso9660_rrip.h", r"RRIP_NM_FLAGS_\w+$", "nm-flags"),
    ("src", NB + "/iso9660_rrip.h", r"SUSP_RRIP_ER_EXT_\w+$", "er-strings"),
    ("src", NB + "/cd9660_archimedes.h", r"(RO_ACCESS_\w+|CDFS_PLING)$", "archimedes-attributes"),
]

L = []  # (source, file, pattern, group, item, value, notes)
def lit(src, f, pat, group, item, value, notes=""):
    L.append((src, f, pat, group, item, value, notes))

# linux: signatures of rock.c, other literals
for s in ("SP", "CE", "ER", "RR", "PX", "PN", "SL", "NM", "CL", "PL", "TF", "ZF", "RE"):
    lit("linux", ROCK_C, r"case SIG\('%s', '%s'\)" % (s[0], s[1]), "susp-signature", s, s,
        "SIG(A,B)=A|B<<8 = 0x%04x; bytes %02x %02x" % (ord(s[0]) | ord(s[1]) << 8, ord(s[0]), ord(s[1])))
lit("linux", ROCK_C, r"SP\.magic\[0\] != 0xbe", "sp-check-bytes", "SP magic[0]", "0xbe")
lit("linux", ROCK_C, r"SP\.magic\[1\] != 0xef", "sp-check-bytes", "SP magic[1]", "0xef")
lit("linux", ROCK_C, r"algo == SIG\('p', 'z'\)", "zf-algorithm", "pz", "pz", "zisofs; SIG('p','z')")
lit("linux", ROCK_C, r"NM\.flags & 6", "nm-flags", "current-or-parent", "0x06", "0x02 '.', 0x04 '..'; reader skips")
lit("linux", ROCK_C, r"NM\.flags & ~1", "nm-flags", "continue", "0x01", "other bits are reported unsupported")
for v, n in ((0, "name"), (2, "current"), (4, "parent"), (8, "root")):
    lit("linux", ROCK_C, r"^\s*case %d:\s*$" % v, "sl-component-flags", n, "0x%02x" % v, "component flags & ~1")
lit("linux", ROCK_C, r"u\.SL\.\s*$|flags & 1\) != 0", "sl-flags", "continue", "0x01", "SL record continues in the next SL entry")
for h, lv in (("40", 1), ("43", 2), ("45", 3)):
    lit("linux", INODE, r"escape\[2\] == 0x%s" % h, "escape-sequence", "joliet-level-%d" % lv,
        "25 2f %s" % h, "Joliet SVD escape sequence")
lit("linux", "fs/isofs/dir.c", r'"ARCHIMEDES"', "system-use-signature", "ARCHIMEDES", "ARCHIMEDES", "non-SUSP system use")

# libisofs
for s, pat in (("PX", r"PX\[0\] = 'P'"), ("TF", r"TF\[0\] = 'T'"), ("PL", r"PL\[0\] = 'P'"), ("RE", r"RE\[0\] = 'R'"),
               ("PN", r"PN\[0\] = 'P'"), ("CL", r"CL\[0\] = 'C'"), ("NM", r"NM\[0\] = 'N'"), ("RR", r"RR\[0\] = 'R'"),
               ("SL", r"SL\[0\] = 'S'"), ("ER", r"ER\[0\] = 'E'"), ("CE", r"data\[0\] = 'C'"), ("SP", r"SP\[0\] = 'S'"),
               ("ES", r"ES\[0\] = 'E'"), ("ZF", r"'Z', 'F'")):
    lit("libisofs", LF if s == "ZF" else LR, pat, "susp-signature", s, s)
for s, f in (("ST", LRR), ("PD", LRR), ("SF", LF), ("AA", LF), ("AL", LF)):
    lit("libisofs", f, r"SUSP_SIG\(\w+, '%s', '%s'\)" % (s[0], s[1]), "susp-signature", s, s)
lit("libisofs", LF, r"SUSP_SIG\(sue, 'Z', '2'\)", "susp-signature", "Z2", "Z2", "zisofs2 entry")
lit("libisofs", LF, r"zisofs_alg\[0\] == 'p'", "zf-algorithm", "pz", "pz", "ZF version 1")
lit("libisofs", LF, r"zisofs_alg\[0\] == 'P'", "zf-algorithm", "PZ", "PZ", "version 2 (zisofs2)")
lit("libisofs", LF, r"SP\.be\[0\] != 0xBE|sue->version\[0\] != 1 \|\| sue->data\.SP", "susp-version", "SP version", "1")
lit("libisofs", LR, r"SP\[4\] = 0xbe", "sp-check-bytes", "SP check bytes", "be ef")
lit("libisofs", LR, r'"IEEE_1282"', "er-identifier", "RRIP 1.12", "IEEE_1282")
lit("libisofs", LR, r'"RRIP_1991A"', "er-identifier", "RRIP 1.10", "RRIP_1991A")
lit("libisofs", LR, r'"AAIP_0200"', "er-identifier", "AAIP 2.0", "AAIP_0200")
lit("libisofs", LR, r"RR\[4\] = 0x89", "rr-entry-flags", "written RR flags", "0x89", "PX|NM|TF as written")
lit("libisofs", LR, r"TF\[4\] = \(1 << 1\)", "tf-flags", "written TF flags", "0x0e|0x80",
    "MODIFY|ACCESS|ATTRIBUTES, 0x80 = 17-byte form")
lit("libisofs", LRR, r"flags & 0x2\)", "sl-component-flags", "current", "0x02")
lit("libisofs", LRR, r"flags & 0x4\)", "sl-component-flags", "parent", "0x04")
lit("libisofs", LRR, r"flags & 0x8\)", "sl-component-flags", "root", "0x08")
lit("libisofs", LRR, r"flags & 0x01\) \? 2 : 1", "sl-component-flags", "continue", "0x01")
lit("libisofs", LF, r"\(buffer\[rx\] & 0xfe\) == 0x90", "eltorito-header-indicator", "section header", "0x90|0x91",
    "bit 0 marks the last header")
lit("libisofs", LE, r"ve->header_id\[0\] = 1", "eltorito-header-indicator", "validation header id", "0x01")
lit("libisofs", LE, r"key_byte1\[0\] = 0x55", "eltorito-key", "key byte 1", "0x55")
lit("libisofs", LE, r"key_byte2\[0\] = 0xAA", "eltorito-key", "key byte 2", "0xaa")
lit("libisofs", LE, r'"EL TORITO SPECIFICATION"', "standard-id", "boot system id", "EL TORITO SPECIFICATION")
lit("libisofs", LE, r"bootable \? 0x88 : 0x00", "eltorito-boot-indicator", "bootable / not bootable", "0x88|0x00")
for v, n, pat in ((0, "no emulation", r"boot_media_type = 0;$"), (1, "1.2 MB floppy", r"boot_media_type = 1;"),
                  (2, "1.44 MB floppy", r"boot_media_type = 2;"), (3, "2.88 MB floppy", r"boot_media_type = 3;"),
                  (4, "hard disk", r"boot_media_type = 4;")):
    lit("libisofs", LE, pat, "eltorito-media", n, str(v))
lit("libisofs", "libisofs/eltorito.h", r"0xef= EFI", "eltorito-platform", "80x86 / PowerPC / Mac / EFI", "0|1|2|0xef")
lit("libisofs", LE, r"se->selec_criteria\[0\] = img->selection_crit\[0\]", "eltorito-selection", "criteria type byte",
    "byte 0 of 20", "libisofs stores it unchanged")
lit("libisofs", "libisofs/libisofs.h", r'Type byte == 0 means "no criteria"', "eltorito-selection", "no criteria", "0")
for f, n, pat, v, g in (
        ("libisofs/ecma119.c", "primary", r"vol\.vol_desc_version\[0\] = 1", "1", "vd-version"),
        ("libisofs/joliet.c", "supplementary (Joliet)", r"vol\.vol_desc_version\[0\] = 1", "1", "vd-version"),
        ("libisofs/iso1999.c", "enhanced (ISO 9660:1999)", r"vol\.vol_desc_version\[0\] = 2", "2", "vd-version"),
        ("libisofs/iso1999.c", "enhanced (ISO 9660:1999)", r"file_structure_version\[0\] = 2", "2", "file-structure-version"),
        ("libisofs/ecma119.c", "primary", r"file_structure_version\[0\] = 1", "1", "file-structure-version"),
        ("libisofs/joliet.c", "Joliet level 3", r'"%/E"', "25 2f 45", "escape-sequence")):
    lit("libisofs", f, pat, g, n, v)

# libarchive
lit("libarchive", LA, r'memcmp\(h \+ 1, "CD001", 5\)', "standard-id", "CD001", "CD001")
lit("libarchive", LA, r"p\[0\] == '%' && p\[1\] == '/'", "escape-sequence", "joliet prefix", "25 2f",
    "third byte 40, 43 or 45")
lit("libarchive", LA, r'"SP\\x07\\x01\\xbe\\xef"', "susp-signature", "SP", "SP", "length 7, version 1, be ef")
for s, pat in (("CE", r"p\[1\] == 'E'"), ("CL", r"p\[1\] == 'L'"), ("NM", r"p\[1\] == 'M'"), ("PN", r"p\[1\] == 'N'"),
               ("PX", r"p\[1\] == 'X'"), ("RE", r"p\[1\] == 'E' && version"), ("RR", r"p\[1\] == 'R' && version"),
               ("ST", r"p\[1\] == 'T'$"), ("TF", r"p\[1\] == 'F'"), ("ER", r"p\[0\] = 'E'"), ("ZF", r"bp\[1\] = 'Z'")):
    lit("libarchive", LW if s in ("ER", "ZF") else LA, pat, "susp-signature", s, s)
lit("libarchive", LA, r"p\[1\] == 'L'", "susp-signature", "PL", "PL", "shares the 'L' test with CL")
lit("libarchive", LA, r"parse_rockridge_SL1\(file,$", "susp-signature", "SL", "SL")
lit("libarchive", LA, r"= 2: \"\.\"", "nm-flags", "current", "0x02")
lit("libarchive", LA, r"= 4: \"\.\.\"", "nm-flags", "parent", "0x04")
lit("libarchive", LA, r"= 1: remainder is name, next", "nm-flags", "continue", "0x01")
lit("libarchive", LA, r"= 32: Implementation specific", "nm-flags", "host", "0x20")
for v, n in (("01", "continue"), ("02", "current"), ("04", "parent"), ("08", "root"), ("10", "volume-root"),
             ("20", "hostname")):
    lit("libarchive", LA, r"case 0x%s: /\*" % v, "sl-component-flags", n, "0x" + v)
lit("libarchive", LW, r"0x37, 0xE4, 0x53, 0x96", "zisofs-magic", "zisofs header magic", "37 e4 53 96 c9 db d6 07")
lit("libarchive", LW, r"p\[0\] = 0x88", "eltorito-boot-indicator", "bootable", "0x88")
lit("libarchive", LW, r"p\[30\] = 0x55", "eltorito-key", "key byte 1", "0x55", "0xaa follows")

# genisoimage and mkisofs: signatures written by rock.c
for src, d in (("cdrkit", "genisoimage"), ("schilytools", "mkisofs")):
    for s, c0, c1 in (("CE", "C", "E"), ("XA", "X", "A"), ("AA", "A", "A"), ("SP", "S", "P"), ("RR", "R", "R"),
                      ("NM", "N", "M"), ("PX", "P", "X"), ("PN", "P", "N"), ("SL", "S", "L"), ("TF", "T", "F"),
                      ("RE", "R", "E"), ("PL", "P", "L"), ("CL", "C", "L"), ("ZF", "Z", "F"), ("ER", "E", "R")):
        lit(src, d + "/rock.c", r"Rock\[l?ipnt\+\+\] = '%s';(?:.*)\n\s*Rock\[l?ipnt\+\+\] = '%s';" % (c0, c1),
            "xa-signature" if s == "XA" else "susp-signature", s, s,
            "Apple entry, not SUSP RRIP" if s == "AA" else "CD-ROM XA record, not SUSP" if s == "XA" else "")
    for lv, ch, h in ((1, "@", "40"), (2, "C", "43"), (3, "E", "45")):
        lit(src, d + "/joliet.c", r"'%s',\s+/\* UCS-level %d" % (ch, lv), "escape-sequence", "joliet-level-%d" % lv,
            "25 2f " + h)
    w = d + "/write.c"
    lit(src, w, r"vol_desc\.version\[0\] = 1;", "vd-version", "primary", "1")
    lit(src, w, r"vol_desc\.version\[0\] = 2;", "vd-version", "enhanced (ISO 9660:1999)", "2")
    lit(src, w, r"vol_desc\.file_structure_version\[0\] = 2;", "file-structure-version", "enhanced (ISO 9660:1999)", "2")
    lit(src, d + "/eltorito.c", r"valid_desc\.key1\[0\] = \(char\) ?0x55", "eltorito-key", "key byte 1", "0x55")
    lit(src, d + "/eltorito.c", r"valid_desc\.key2\[0\] = \(char\) ?0xAA", "eltorito-key", "key byte 2", "0xaa")

lit("libarchive", LW, r'"RRIP_1991A"', "er-identifier", "RRIP 1.10", "RRIP_1991A")
for v, n, pat in ((0, "boot record", r"VDT_BOOT_RECORD=0"), (1, "primary", r"VDT_PRIMARY=1"),
                  (2, "supplementary", r"VDT_SUPPLEMENTARY=2"), (255, "set terminator", r"VDT_TERMINATOR=255")):
    lit("libarchive", LW, pat, "vd-type", n, str(v))
lit("libarchive", LW, r"vd_ver = fst_ver = 2;", "vd-version", "enhanced (ISO 9660:1999)", "2", "also file structure version")
lit("libarchive", LW, r"vd_ver = fst_ver = 1;", "vd-version", "primary / Joliet", "1", "also file structure version")
for src, d, main_c in (("cdrkit", "genisoimage", "genisoimage.c"), ("schilytools", "mkisofs", "mkisofs.c")):
    for i in ("RRIP_1991A", "IEEE_P1282"):
        lit(src, d + "/" + main_c, r'generate_rr_extension_record\("%s"' % i, "er-identifier", i, i)
    lit(src, d + "/rock.c", r"#define\s+SU_VERSION\s+1", "susp-version", "SU_VERSION", "1")
    lit(src, d + "/rock.c", r"\b0x0e\b", "tf-flags", "written TF flags", "0x0e",
        "0x0f with creation time (QNX); mkisofs sets 0x80 for the 17-byte form")
    lit(src, d + "/rock.c", r"0x37, 0xE4, 0x53, 0x96", "zisofs-magic", "zisofs header magic", "37 e4 53 96 c9 db d6 07")

# NetBSD reader dispatch tables
RRIP_C = "sys/fs/cd9660/cd9660_rrip.c"
for s in ("PX", "TF", "PN", "RR", "CE", "ST", "NM", "CL", "PL", "RE", "SL", "ER"):
    lit("src", RRIP_C, r'\{ "%s",' % s, "susp-signature", s, s)
lit("src", "sys/fs/cd9660/iso.h", r"ASSOCCHAR\s+'='", "associated-name-prefix", "ASSOCCHAR", "'='",
    "NetBSD name mapping; not stored by the format")

# ECMA-119 6th edition
for v, n in ((0, "boot record"), (1, "primary"), (2, "supplementary or enhanced"), (3, "volume partition"),
             (255, "set terminator")):
    lit("ecma-119", ECMA, r"number %d shall mean that the volume descriptor is" % v, "vd-type", n, str(v), "9.1.2")
lit("ecma-119", ECMA, r"numbers 4 to 254 are reserved", "vd-type", "reserved", "4-254", "9.1.2")
lit("ecma-119", ECMA, r"The characters in this field shall be CD001", "standard-id", "CD001", "CD001", "9.1.3")
lit("ecma-119", ECMA, r"1 shall indicate the structure of this Ecma Standard\.", "vd-version", "primary", "1", "9.4.4")
lit("ecma-119", ECMA, r"For a supplementary volume descriptor, 1 shall indicate", "vd-version",
    "supplementary / enhanced", "1|2", "9.5.3")
lit("ecma-119", ECMA, r"For a primary volume descriptor or for a supplementary volume descriptor, 1", "file-structure-version",
    "primary, supplementary / enhanced", "1|2", "9.4.31")
lit("ecma-119", ECMA, r"Table 10 -- File flags$", "file-flags", "Existence (hidden)", "bit 0", "Table 10")
for n, b in (("Directory", "bit 1"), ("Associated file", "bit 2"), ("Record", "bit 3"), ("Protection", "bit 4"),
             ("Reserved", "bits 5-6"), ("Multi-extent", "bit 7")):
    pat = {"Protection": r"^\s*4\s+Protection\s", "Reserved": r"5 to 6\s+Reserved",
           "Multi-extent": r"^\s*7\s+Multi-extent", "Directory": r"^\s*1\s+Directory\s",
           "Associated file": r"^\s*2\s+Associated file", "Record": r"^\s*3\s+Record\s"}[n]
    lit("ecma-119", ECMA, pat, "file-flags", n, b, "Table 10")
lit("ecma-119", ECMA, r"^Bit 0:$", "volume-flags", "unregistered escape sequences", "bit 0", "9.5.4")
for b, n in ((0, "system user may not read"), (2, "system user may not execute"), (4, "owner may not read"),
             (6, "owner may not execute"), (8, "group may not read"), (10, "group may not execute"),
             (12, "others may not read"), (14, "others may not execute")):
    lit("ecma-119", ECMA, r"Table 13 -- Permissions", "permissions", n, "bit %d" % b,
        "Table 13; the text extraction loses the bit rows, numbering per the table; odd bits shall be ONE")
lit("ecma-119", ECMA, r"Table 13 -- Permissions", "permissions", "odd bits shall be ONE", "bits 1,3,5,7,9,11,13,15",
    "Table 13")
for v, n in ((0, "not specified"), (1, "fixed-length"), (2, "variable-length, RCW 8.2.2"),
             (3, "variable-length, RCW 8.2.3")):
    lit("ecma-119", ECMA, r"number %d shall mean that the (structure of the information recorded|information in the file is)" % v,
        "record-format", n, str(v), "10.5.9")
lit("ecma-119", ECMA, r"numbers 128 to 255 are reserved for system use", "record-format", "system use", "128-255", "10.5.9")
for v, n, pat in ((0, "LF before, CR after", r"number 0 shall mean that each record shall be preceded"),
                  (1, "Fortran vertical spacing", r"number 1 shall mean that the first byte of a record"),
                  (2, "record has its own control", r"number 2 shall mean that the record contains")):
    lit("ecma-119", ECMA, pat, "record-attributes", n, str(v), "10.5.10")
for h, lv in (("40", 1), ("43", 2), ("45", 3)):
    lit("ecma-119", ECMA, r"UCS-2\s+Level %d\s+2/5.*\(%s\)" % (lv, h), "escape-sequence", "joliet-level-%d" % lv,
        "25 2f " + h, "Annex C, Table C.1")
lit("ecma-119", ECMA, r"Table C\.2 -- Separator", "separator", "SEPARATOR 1 / SEPARATOR 2", "2e / 3b",
    "Unicode volume: 00 2e / 00 3b")
lit("ecma-119", ECMA, r"The root directory shall be identified by a directory identifier consisting of a single \(00\)",
    "reserved-identifier", "root / self", "00", "8.6.2")
lit("ecma-119", ECMA, r"single \(00\) byte or a single \(01\) byte", "reserved-identifier", "parent", "01", "8.6.2")


class Tree:
    def __init__(self, root, tags):
        self.root, self.tags, self.cache = root, tags, {}

    def read(self, src, files):
        files = files if isinstance(files, tuple) else (files,)
        for f in files:
            if (src, f) not in self.cache:
                self.cache[src, f] = self._load(src, f)
            if self.cache[src, f] is not None:
                return f, self.cache[src, f]
        return files[0], None

    def _load(self, src, f):
        tag = self.tags[src]
        d = self.root / src / tag
        if d.is_dir():
            p = d / f
            return p.read_text(encoding="utf-8", errors="replace") if p.is_file() else None
        co = self.root / src / TAGS[src]
        if subprocess.run(["git", "-C", str(co), "rev-parse", "-q", "--verify", tag + "^{commit}"],
                          capture_output=True).returncode:
            sys.exit(f"error: tag {tag} of {src} is neither cached nor in {co}")
        r = subprocess.run(["git", "-C", str(co), "show", f"{tag}:{f}"], capture_output=True)
        return r.stdout.decode("utf-8", "replace") if r.returncode == 0 else None


DEF = re.compile(r"^[ \t]*#[ \t]*define[ \t]+([A-Za-z_]\w*)(?![\w(])[ \t]+(.*?)[ \t]*$", re.M)


def blank_comments(t):
    t = re.sub(r"/\*.*?\*/", lambda m: re.sub(r"[^\n]", " ", m.group(0)), t, flags=re.S)
    return re.sub(r"//[^\n]*", "", t)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src-root", default=os.environ.get("CORPUS_SRC") or str(Path.home() / ".cache/corpus-src"))
    ap.add_argument("--out", required=True)
    ap.add_argument("--at-tag", default="")
    a = ap.parse_args()
    tags = dict(TAGS)
    for kv in filter(None, a.at_tag.split(",")):
        k, v = kv.split("=", 1)
        if k not in tags:
            sys.exit(f"error: unknown source {k}")
        tags[k] = v
    tree = Tree(Path(a.src_root), tags)
    rows, seen, errs, absent = [], set(), [], 0

    def add(src, group, item, value, ref, how, notes):
        g = (TREE.get(src, src + ":")) + group
        key = f"{item}|{g}|{value}"
        if key not in seen:
            seen.add(key)
            rows.append((item, g, value, key, ref, how, notes))

    def missing(src, group, item, what):
        nonlocal absent
        if tags[src] == TAGS[src]:
            errs.append(f"{src}: {what} ({group} {item})")
        else:
            absent += 1
            add(src, group, item, "not present at " + tags[src], f"{src}:-:0", "table", what)

    defchecked = 0
    for src, files, rx, group in DEFINES:
        f, text = tree.read(src, files)
        if text is None:
            missing(src, group, rx, f"file {f} absent")
            continue
        clean = blank_comments(text)
        hits = [m for m in DEF.finditer(clean) if re.match(rx, m.group(1))]
        # second count: a plain line scan of the raw text
        second = {m.group(1) for l in text.splitlines()
                  for m in [re.match(r"\s*#\s*define\s+(\w+)\s+\S", l)] if m and re.match(rx, m.group(1))}
        if second != {m.group(1) for m in hits}:
            errs.append(f"self-check {src}:{f} {group}: {sorted(second ^ {m.group(1) for m in hits})}")
        if not hits:
            missing(src, group, rx, f"no #define in {f}")
        for m in hits:
            val = m.group(2).strip()
            val = val[1:].strip() if val.startswith("=") else val
            add(src, group, m.group(1), val, f"{src}:{f}:{clean.count(chr(10), 0, m.start()) + 1}", "define", "")
            defchecked += 1

    for src, f, pat, group, item, value, notes in L:
        _, text = tree.read(src, f)
        if text is None:
            missing(src, group, item, f"file {f} absent")
            continue
        m = re.search(pat, text, re.M)
        if not m:
            missing(src, group, item, f"pattern not found in {f}: {pat}")
            continue
        add(src, group, item, value, f"{src}:{f}:{text.count(chr(10), 0, m.start()) + 1}", "table", notes)

    # self-check: every signature a reader tests must be a row of its tree
    have = {(r[1], r[0]) for r in rows} | {(r[1], r[2]) for r in rows}
    sigs = 0
    for src, files, rx in (("linux", [ROCK_C], r"SIG\('([A-Z])', ?'([A-Z0-9])'\)"),
                           ("libisofs", [LF, LRR], r"SUSP_SIG\(\w+, '([A-Z])', '([A-Z0-9])'\)"),
                           ("src", [RRIP_C], r'\{ "([A-Z])([A-Z])",'),
                           ("libarchive", [LA], None)):
        found = set()
        for f in files:
            _, text = tree.read(src, f)
            if text is None:
                continue
            if rx:
                found |= {x + y for x, y in re.findall(rx, text)}
            else:
                cur = None
                for l in text.splitlines():
                    c = re.match(r"\s*case '([A-Z])':", l)
                    cur = c.group(1) if c else cur
                    if cur:
                        found |= {cur + y for y in re.findall(r"p\[1\] == '([A-Z])'", l)}
        g = TREE.get(src, src + ":") + "susp-signature"
        lost = sorted(s for s in found if (g, s) not in have)
        sigs += len(found)
        if lost or (not found and tags[src] == TAGS[src]):
            errs.append(f"self-check {src}: signatures not listed: {lost or 'none found'}")

    if errs:
        print(f"error: {len(errs)}: " + "; ".join(errs[:8]), file=sys.stderr)
        return 1
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("item\tgroup\tvalue\tkey\tref\thow\tnotes\n")
        for r in sorted(rows, key=lambda r: (r[1], r[4], r[0])):
            fh.write("\t".join(x.replace("\t", " ") for x in r) + "\n")
    ndef = sum(1 for r in rows if r[5] == "define")
    print(f"{len(rows)} rows ({ndef} define, {len(rows) - ndef} table, {absent} not present), "
          f"{len({r[1] for r in rows})} groups; self-check: {defchecked} defines, {sigs} reader signatures ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
