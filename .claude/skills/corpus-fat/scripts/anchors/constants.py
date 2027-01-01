#!/usr/bin/env python3
"""constants.py - extract the FAT on-disk constants and the code-page tables (anchor lists "constants" and "code-pages").

Run:    python -I constants.py --out constants.tsv --out-codepages code-pages.tsv
            [--src-root DIR] [--repo-root DIR] [--at-tag NAME=TAG[,NAME=TAG]]
        (--out-dir DIR writes DIR/constants.tsv and DIR/code-pages.tsv instead.)  NAME is linux, dosfstools, mtools, kernel
        or format. Without --at-tag the tags pinned in <repo-root>/catalog/fat/sources.json are used (repo-root defaults to
        the current directory; built-in defaults if the file is absent). With --at-tag refs carry @TAG.
Needs:  Python 3.8+, standard library only; git on PATH for trees that are only a .git checkout. Source trees at
        <src-root>/<name>/<tag> (src-root defaults to $CORPUS_SRC or ~/.cache/corpus-src); an empty or git-only tree dir is
        read with `git show <tag>:<path>`.
Output: TSV  item<TAB>group<TAB>value<TAB>key<TAB>ref<TAB>how<TAB>notes   (key = item|group|value, unique), sorted by group,
        item. Groups of other trees are prefixed "dosfstools:", "mtools:", "kernel:", "format:"; linux rows are unprefixed.
        value is hex (0x..); a string define gives the bytes in hex; an expression that cannot be folded gives an empty
        value with the expression in notes. notes = the defining expression and a few words of meaning.
Method: (1) `define` rows: object-like `#define NAME value` lines (comments stripped, continuations joined) whose NAME matches
        a group pattern; the value is folded by a small C integer evaluator over the file's own defines (casts, shifts, |, &,
        ~, char literals; sizeof or runtime names are left as expression). (2) `literal` rows: a number that the code
        branches on or writes without a #define is read from the source line by a regular expression with one capture group
        (the number), so no value is typed from memory; a pattern that matches nothing at the pinned tag exits 1. (3)
        code-pages: `.charset = "x"` of every fs/nls table, the Kconfig defaults, dosfstools and mtools tables.
        Self-check: the define lines (plain line scan, no joining) and the literal matches (a whole-text scan) are counted
        again per (file, group) and must equal pass 1; the nls count is checked against `register_nls(` calls.
REQUIRED_FROM: per input (file) the release from which it must exist; before it a missing file gives one
        "not present at <tag>" row (value empty); from it on, a failure (exit 1). At a tag other than the pinned one a
        define or literal pattern with no match also gives a "not present" row (the constant is of another era);
        at the pinned tag it is a failure.
Exit:   0 on success; 1 on a missing required input, too few rows, self-check mismatch, bad tag or timeout (600 s).
"""
import argparse
import json
import os
import re
import subprocess
import sys
import time

T0 = time.time()
TOTAL_S = 600


class Fail(Exception):
    pass


class Missing(Fail):
    pass


DEFAULT_TAGS = {"linux": "v7.3", "dosfstools": "v4.2", "mtools": "4.0.50", "kernel": "ke2046", "format": "v0.92a"}
PREFIX = {"linux": "", "dosfstools": "dosfstools:", "mtools": "mtools:", "kernel": "kernel:", "format": "format:"}

# (source, file) -> first release that has the file; unlisted inputs are required at every tag
REQUIRED_FROM = {
    ("linux", "include/uapi/linux/msdos_fs.h"): "v3.7",
    ("dosfstools", "src/fsck.fat.h"): "v3.0.0",
    ("dosfstools", "src/mkfs.fat.c"): "v3.0.0",
    ("dosfstools", "src/msdos_fs.h"): "v3.0.0",
    ("dosfstools", "src/lfn.c"): "v3.0.0",
    ("dosfstools", "src/boot.c"): "v3.0.0",
    ("dosfstools", "src/check.c"): "v3.0.0",
    ("dosfstools", "src/fat.c"): "v3.0.0",
    ("dosfstools", "src/charconv.h"): "v4.0",
    ("dosfstools", "src/charconv.c"): "v4.0",
}

# ALT_PATHS: (source, file at the pinned layout) -> files that hold the same thing in an older layout, tried in order when the
# pinned path is missing at the tag (linux before the fs/fat split: vfat code in fs/vfat/namei.c, msdos in fs/msdos/namei.c,
# headers in include/linux, the FAT Kconfig in fs/Kconfig; dosfstools v2.x: mkdosfs/ and dosfsck/ at the top level).
ALT_PATHS = {
    ("linux", "include/uapi/linux/msdos_fs.h"): ["include/linux/msdos_fs.h"],
    ("linux", "fs/fat/namei_vfat.c"): ["fs/vfat/namei.c"],
    ("linux", "fs/fat/namei_msdos.c"): ["fs/msdos/namei.c"],
    ("linux", "fs/fat/Kconfig"): ["fs/Kconfig"],
    ("dosfstools", "src/fsck.fat.h"): ["src/dosfsck.h", "dosfsck/dosfsck.h"],
    ("dosfstools", "src/mkfs.fat.c"): ["src/mkdosfs.c", "mkdosfs/mkdosfs.c"],
    ("dosfstools", "src/msdos_fs.h"): ["dosfsck/msdos_fs.h"],
    ("dosfstools", "src/lfn.c"): ["dosfsck/lfn.c"],
    ("dosfstools", "src/boot.c"): ["dosfsck/boot.c"],
    ("dosfstools", "src/check.c"): ["dosfsck/check.c"],
    ("dosfstools", "src/fat.c"): ["dosfsck/fat.c"],
}

# ------------------------------------------------------------------ spec
# DEFINES: (source, file, group, name regex (full match), meaning)
DEFINES = [
    ("linux", "include/uapi/linux/msdos_fs.h", "attr", r"ATTR_(NONE|RO|HIDDEN|SYS|VOLUME|DIR|ARCH)", "directory entry attribute bit"),
    ("linux", "include/uapi/linux/msdos_fs.h", "attr", r"ATTR_(UNUSED|EXT)", "attribute combination"),
    ("linux", "include/uapi/linux/msdos_fs.h", "case-bits", r"CASE_LOWER_\w+", "case bit of the reserved byte (offset 12)"),
    ("linux", "include/uapi/linux/msdos_fs.h", "name-marker", r"DELETED_FLAG|MSDOS_DOT|MSDOS_DOTDOT", "name[0] marker / dot names"),
    ("linux", "include/uapi/linux/msdos_fs.h", "lfn", r"FAT_LFN_LEN|MSDOS_SLOTS|MSDOS_LONGNAME", "long file name limit"),
    ("linux", "include/uapi/linux/msdos_fs.h", "fat-entry", r"FAT_START_ENT|BAD_FAT(12|16|32)|EOF_FAT(12|16|32)|FAT_ENT_\w+", "FAT entry value"),
    ("linux", "include/uapi/linux/msdos_fs.h", "cluster-limit", r"MAX_FAT(12|16|32)", "largest cluster number by FAT type"),
    ("linux", "include/uapi/linux/msdos_fs.h", "signature", r"FAT_FSINFO_SIG\d", "FSInfo signature"),
    ("linux", "include/uapi/linux/msdos_fs.h", "state", r"FAT_STATE_DIRTY", "boot sector volume state bit"),
    ("linux", "include/uapi/linux/msdos_fs.h", "limit", r"MSDOS_NAME|FAT_MAX_DIR_\w+|MSDOS_DIR_BITS|SECTOR_SIZE|SECTOR_BITS|MSDOS_DPS_BITS|MSDOS_DPB_BITS|MSDOS_ROOT_INO|MSDOS_FSINFO_INO", "name, directory and sector limit"),
    ("linux", "fs/fat/inode.c", "epoch", r"FAT_(DATE_MIN|DATE_MAX|TIME_MAX)", "date/time field bound (packed)"),
    ("linux", "fs/fat/misc.c", "epoch", r"DAYS_DELTA|YEAR_2100", "FAT epoch (1980) to Unix epoch"),
    ("linux", "fs/fat/dir.c", "lfn", r"FAT_MAX_UNI_CHARS", "long name characters (slots * 13)"),
    ("dosfstools", "src/msdos_fs.h", "attr", r"ATTR_(NONE|RO|HIDDEN|SYS|VOLUME|DIR|ARCH|UNUSED)", "directory entry attribute bit"),
    ("dosfstools", "src/msdos_fs.h", "name-marker", r"DELETED_FLAG|MSDOS_DOT|MSDOS_DOTDOT", "name[0] marker / dot names"),
    ("dosfstools", "src/msdos_fs.h", "limit", r"MSDOS_NAME|SECTOR_SIZE|MSDOS_DPS_BITS|MSDOS_DIR_BITS", "name and sector limit"),
    ("dosfstools", "src/fsck.fat.h", "attr", r"VFAT_LN_ATTR", "LFN slot attribute"),
    ("dosfstools", "src/fsck.fat.h", "state", r"FAT_STATE_DIRTY|FAT_NEED_SURFACE_TEST", "boot sector volume state bit"),
    ("dosfstools", "src/fsck.fat.h", "fat-entry1", r"FAT(16|32)_FLAG_\w+", "FAT entry 1 clean-shutdown / hard-error bit"),
    ("dosfstools", "src/lfn.c", "lfn", r"LFN_ID_\w+", "LFN slot id bit/mask"),
    ("dosfstools", "src/mkfs.fat.c", "signature", r"MSDOS_EXT_SIGN|BOOT_SIGN", "boot sector signature"),
    ("dosfstools", "src/mkfs.fat.c", "fs-type-label", r"MSDOS_FAT(12|16|32)_SIGN|NO_NAME", "boot sector fs-type / default label text"),
    ("dosfstools", "src/mkfs.fat.c", "cluster-limit", r"(MAX|MIN)_CLUST_\d+", "cluster count limit between FAT types"),
    ("dosfstools", "src/mkfs.fat.c", "fat-entry", r"FAT_BAD", "bad-cluster entry (FAT32)"),
    ("dosfstools", "src/mkfs.fat.c", "limit", r"OLDGEMDOS_MAX_SECTORS|GEMDOS_MAX_\w+|BOOTCODE_SIZE|BOOTCODE_FAT32_SIZE|HARD_SECTOR_SIZE", "GEMDOS / boot code size limit"),
    ("mtools", "msdos.h", "name-marker", r"DELMARK|ENDMARK", "name[0] marker"),
    ("mtools", "msdos.h", "case-bits", r"EXTCASE|BASECASE", "case bit of the reserved byte"),
    ("mtools", "msdos.h", "signature", r"INFOSECT_SIGNATURE\d", "FSInfo signature"),
    ("mtools", "msdos.h", "cluster-limit", r"FAT(12|16|32)", "max number + 1 of clusters per FAT type"),
    ("mtools", "msdos.h", "attr", r"ATTR_(ARCHIVE|DIR|LABEL|SYSTEM|HIDDEN|READONLY)", "directory entry attribute bit"),
    ("mtools", "msdos.h", "limit", r"MDIR_SIZE|MAX_SECTOR|MAX_CLUSTER", "directory entry size / sector and cluster size limit"),
    ("mtools", "vfat.c", "lfn", r"VSE_LAST", "last LFN slot bit"),
    ("mtools", "vfat.h", "lfn", r"MAX_VFAT_SUBENTRIES|VSE_NAMELEN|MAX_VNAMELEN", "LFN limit"),
    ("kernel", "hdr/fat.h", "attr", r"D_(NORMAL|RDONLY|HIDDEN|SYSTEM|VOLID|DIR|ARCHIVE|DEVICE|LFN|ALL)", "directory entry attribute bit"),
    ("kernel", "hdr/fat.h", "name-marker", r"DELETED|EXT_DELETED", "name[0] marker (DELETED = escaped E5)"),
    ("kernel", "hdr/fat.h", "fat-entry", r"FREE|LONG_LAST_CLUSTER|LONG_BAD|MASK12|MASK16|BAD12|BAD16", "FAT entry value / mask"),
    ("kernel", "hdr/fat.h", "cluster-limit", r"FAT_MAGIC(16|32)?", "cluster count that decides the FAT type"),
    ("kernel", "hdr/fat.h", "limit", r"DIRENT_SIZE|FNAME_SIZE|FEXT_SIZE", "directory entry / name size"),
    ("kernel", "kernel/initdisk.c", "signature", r"MSDOS_EXT_SIGN", "extended boot signature"),
]

# LITERALS: (source, file, group, item, regex with one capture group = the number, all-matches, meaning, fixed)
# fixed: value when the matched text is not a number (e.g. a function name): "0x0" style value or "-" (empty value).
LITERALS = [
    ("linux", "fs/fat/dir.c", "lfn", "LFN_LAST_SLOT_BIT", r"if \(!\(id & (0x40)\)\)", False, "last-slot bit of the LFN id byte", None),
    ("linux", "fs/fat/dir.c", "name-marker", "ESCAPED_E5", r"work\[0\] == (0x05)", False, "name[0]=0x05 stands for a first byte 0xE5", None),
    ("linux", "fs/fat/namei_vfat.c", "name-marker", "ESCAPED_E5_WRITE", r"base\[0\] = (0x05)", False, "writes 0x05 for a first byte 0xE5", None),
    ("linux", "include/uapi/linux/msdos_fs.h", "name-marker", "END_OF_DIR", r"(#define IS_FREE\(n\))\s+\(!\*\(n\)", False, "name[0]==0x00 marks free/end of directory", "0x0"),
    ("linux", "fs/fat/fat.h", "lfn", "LFN_CHECKSUM", r"(static inline unsigned char fat_checksum)\(", False, "checksum of the 11-byte short name (rotate right + add)", "-"),
    ("linux", "fs/fat/inode.c", "boot-jump", "JUMP_SHORT", r"ignored\[0\] != (0xeb)", False, "boot sector byte 0 jump (short)", None),
    ("linux", "fs/fat/inode.c", "boot-jump", "JUMP_NOP", r"ignored\[2\] != (0x90)", False, "boot sector byte 2 after a short jump", None),
    ("linux", "fs/fat/inode.c", "boot-jump", "JUMP_NEAR", r"ignored\[0\] != (0xe9)", False, "boot sector byte 0 jump (near)", None),
    ("linux", "fs/fat/fatent.c", "fat-entry", "FAT12_MASK", r"next &= (0x0fff)", False, "12-bit entry mask", None),
    ("linux", "fs/fat/fatent.c", "fat-entry", "FAT32_MASK", r"& (0x0fffffff);", False, "28-bit entry mask of FAT32", None),
    ("linux", "fs/fat/inode.c", "media", "DEFAULT_FLOPPY_MEDIA", r"\.media\s*=\s*(0x[0-9A-Fa-f]+)", True, "media byte of a built-in floppy geometry", None),
    ("dosfstools", "src/boot.c", "media", "MEDIA", r"^\s*\{?\s*(0x[0-9a-f]{2}),\s*\"", True, "media byte known to fsck.fat (mediabytes[])", None),
    ("dosfstools", "src/boot.c", "signature", "FSINFO_SIG2", r"i->signature = htole32\((0x61417272)\)", False, "FSInfo struct signature", None),
    ("dosfstools", "src/boot.c", "signature", "FSINFO_TRAIL_SIG", r"i->boot_sign = htole32\((0xaa550000)\)", False, "FSInfo trail signature", None),
    ("dosfstools", "src/boot.c", "signature", "EXT_BOOT_SIG", r"extended_sig == (0x29)", False, "extended boot signature", None),
    ("dosfstools", "src/boot.c", "name-marker", "ESCAPED_E5", r"de\.name\[0\] = (0x05)", False, "writes 0x05 for a first byte 0xE5", None),
    ("dosfstools", "src/check.c", "name-marker", "ESCAPED_E5", r"name\[0\] == (0x05)", False, "0x05 allowed as first name byte", None),
    ("dosfstools", "src/fat.c", "fat-entry", "FAT32_MASK", r"entry->value = e & (0xfffffff)", False, "28-bit entry mask of FAT32", None),
    ("dosfstools", "src/fsck.fat.h", "fat-entry", "FAT_BAD", r"define FAT_BAD\(fs\)\s+\((0x[0-9a-f]+)", False, "bad-cluster entry (low bits; extended by FAT_EXTD)", None),
    ("dosfstools", "src/fsck.fat.h", "fat-entry", "FAT_EOF_MIN", r"FAT_IS_EOF\(fs,v\)\s+\(\(uint32_t\)\(v\) >= \((0xff8)", False, "smallest end-of-chain entry (low bits)", None),
    ("dosfstools", "src/mkfs.fat.c", "fat-entry", "FAT_EOF", r"define FAT_EOF\s+\(atari_format \? 0x0fffffff : (0x0ffffff8)\)", False, "end-of-chain entry written by mkfs.fat (FAT32)", None),
    ("dosfstools", "src/lfn.c", "lfn", "LFN_CHECKSUM", r"(lfn_fix_checksum)\(", False, "checksum of the short name (alias_checksum)", "-"),
    ("mtools", "msdos.h", "signature", "EXT_BOOT_SIG_BPB4_28", r"dos4 == (0x28)", False, "older extended boot signature (serial only)", None),
    ("mtools", "msdos.h", "signature", "EXT_BOOT_SIG_BPB4_29", r"dos4 == (0x29)", False, "extended boot signature", None),
    ("mtools", "vfat.c", "lfn", "VSE_ID_MASK", r"& (0x1f) = VSE ID", False, "slot number mask of the LFN id byte", None),
    ("mtools", "vfat.c", "lfn", "VSE_ATTRIBUTE", r"vse->attribute = (0x0f)", False, "LFN slot attribute", None),
    ("mtools", "mformat.c", "media", "HARD_DISK_MEDIA", r"\*descr = (0xf8)", False, "media byte for a hard disk", None),
    ("mtools", "mformat.c", "fat-entry", "BAD_FAT16", r"fatEncode\(Fs, i\+2, (0xfff7)\)", False, "bad-cluster entry written by mformat (FAT16)", None),
    ("mtools", "mformat.c", "signature", "EXT_BOOT_SIG", r"labelBlock->dos4 = (0x29)", False, "extended boot signature written", None),
    ("mtools", "init.c", "media", "MEDIA_MASK", r"\(media & ~7\) == (0xf8)", False, "media bytes 0xF8-0xFF accepted", None),
    ("mtools", "fat.c", "fat-entry", "FAT32_MASK", r"define FAT32_ADDR (0x0fffffff)", False, "28-bit entry mask of FAT32", None),
    ("mtools", "fat.c", "fat-entry", "FAT32_END_FAT", r"end_fat = (0xfffffff)", False, "end-of-chain threshold (FAT32)", None),
    ("kernel", "kernel/lfnapi.c", "lfn", "LFN_LAST_SLOT_BIT", r"id \|= (0x40)", False, "last-slot bit of the LFN id byte", None),
    ("kernel", "kernel/dsk.c", "signature", "EXT_BOOT_SIG_29", r"extended_BPB_signature == (0x29)", True, "extended boot signature", None),
    ("kernel", "kernel/dsk.c", "signature", "EXT_BOOT_SIG_28", r"extended_BPB_signature == (0x28)", True, "older extended boot signature", None),
    ("kernel", "kernel/dsk.c", "signature", "BOOT_SIG_HI", r"DiskTransferBuffer\[0x1ff\] != (0xaa)", False, "boot signature byte 511 (0x55 at 510)", None),
    ("kernel", "kernel/initdisk.c", "media", "HARD_DISK_MEDIA", r"bpb_mdesc = (0xf8)", False, "media byte of a hard disk default BPB", None),
    ("format", "createfs.c", "signature", "EXT_BOOT_SIG", r"signature_byte=(0x29)", False, "extended boot signature", None),
    ("format", "createfs.c", "signature", "FSINFO_SIG1", r"lead_signature\s*=\s*(0x41615252)", False, "FSInfo lead signature", None),
    ("format", "createfs.c", "signature", "FSINFO_SIG2", r"struc_signature\s*=\s*(0x61417272)", False, "FSInfo struct signature", None),
    ("format", "createfs.c", "signature", "FSINFO_TRAIL_SIG", r"trailing_signature\s*=\s*(0xaa550000)", False, "FSInfo trail signature", None),
    ("format", "createfs.c", "signature", "BOOT_SIG_HI", r"sector_buffer\[511\]=(0xaa)", False, "boot signature byte 511 (0x55 at 510)", None),
    ("format", "floppy.h", "media", "HD_MEDIA", r"512,0,1,2,512,\s*0,(0xf8)", False, "media byte in the hard disk geometry row", None),
]

# minimum rows per source at the pinned tag (a short list cannot pass)
MIN_ROWS = {"linux": 40, "dosfstools": 25, "mtools": 20, "kernel": 15, "format": 4}

PINNED = {}


# ------------------------------------------------------------------ source access
def vkey(tag):
    nums = re.findall(r"\d+", tag)
    return tuple(int(n) for n in nums) if nums else None


def at_or_after(tag, req):
    a, b = vkey(tag), vkey(req)
    if a is None or b is None:
        return True
    return a >= b


def find_checkout(root, name, tag):
    base = os.path.join(root, name)
    cands = [os.path.join(base, tag), base]
    if os.path.isdir(base):
        cands += [os.path.join(base, d) for d in sorted(os.listdir(base))]
    for c in cands:
        if os.path.exists(os.path.join(c, ".git")):
            r = subprocess.run(["git", "-C", c, "rev-parse", "--verify", "--quiet", tag + "^{commit}"], capture_output=True)
            if r.returncode == 0:
                return c
    return None


class Source:
    def __init__(self, root, name, tag):
        self.name, self.tag = name, tag
        self.dir = os.path.join(root, name, tag)
        self.use_dir = os.path.isdir(self.dir) and any(e != ".git" for e in os.listdir(self.dir))
        self.git = None
        if not self.use_dir or os.path.exists(os.path.join(self.dir, ".git")):
            self.git = find_checkout(root, name, tag)
        if not self.use_dir and not self.git:
            raise Fail(f"{name}: no tree at {self.dir} and no git checkout under {os.path.join(root, name)} has tag {tag}")
        self.cache = {}

    def read(self, path):
        if path in self.cache:
            return self.cache[path]
        p = os.path.join(self.dir, path)
        if self.use_dir and os.path.isfile(p):
            data = open(p, "rb").read()
        elif not self.git:
            raise Missing(f"{self.name}@{self.tag}: missing file {path}")
        else:
            r = subprocess.run(["git", "-C", self.git, "show", f"{self.tag}:{path}"], capture_output=True)
            if r.returncode != 0:
                err = r.stderr.decode(errors="replace").strip()
                gone = "does not exist in" in err or "exists on disk, but not in" in err
                raise (Missing if gone else Fail)(f"{self.name}@{self.tag}: git show failed for {path}: {err}")
            data = r.stdout
        text = data.decode("utf-8", errors="replace").replace("\r\n", "\n")
        self.cache[path] = text
        return text

    def ls(self, path):
        p = os.path.join(self.dir, path)
        if self.use_dir and os.path.isdir(p):
            return sorted(os.listdir(p))
        if not self.git:
            raise Missing(f"{self.name}@{self.tag}: missing directory {path}")
        r = subprocess.run(["git", "-C", self.git, "ls-tree", "--name-only", self.tag, path.rstrip("/") + "/"], capture_output=True)
        out = [x for x in r.stdout.decode().split("\n") if x]
        if r.returncode != 0 or not out:
            raise Missing(f"{self.name}@{self.tag}: missing directory {path}")
        return sorted(os.path.basename(x) for x in out)


def read_alt(src, path):
    """-> (text, path actually read). The pinned path first; when it is missing at a tag, the older-layout paths of ALT_PATHS
    (a handled form, not an absence); Missing is raised when none exists."""
    try:
        return src.read(path), path
    except Missing as e:
        for alt in ALT_PATHS.get((src.name, path), []):
            try:
                return src.read(alt), alt
            except Missing:
                pass
        raise e


def check_time():
    if time.time() - T0 > TOTAL_S:
        raise Fail("timeout: 600 s total")


# ------------------------------------------------------------------ C text helpers
def strip_comments(text):
    """Remove /* */ and // comments; newlines are kept so line numbers stay."""
    out, i, n = [], 0, len(text)
    while i < n:
        if text.startswith("/*", i):
            j = text.find("*/", i + 2)
            j = n if j < 0 else j + 2
            out.append("\n" * text.count("\n", i, j))
            i = j
        elif text.startswith("//", i):
            j = text.find("\n", i)
            i = n if j < 0 else j
        elif text[i] == '"':
            j = i + 1
            while j < n and text[j] != '"' and text[j] != "\n":
                j += 2 if text[j] == "\\" else 1
            out.append(text[i:j + 1])
            i = j + 1
        else:
            out.append(text[i])
            i += 1
    return "".join(out)


def defines_pass1(text):
    """-> list of (line_no, name, value_text) for object-like #defines (continuations joined, comments gone)."""
    lines = strip_comments(text).split("\n")
    res, i = [], 0
    while i < len(lines):
        ln = lines[i]
        start = i
        while ln.rstrip().endswith("\\") and i + 1 < len(lines):
            i += 1
            ln = ln.rstrip()[:-1] + " " + lines[i]
        i += 1
        m = re.match(r"\s*#\s*define\s+([A-Za-z_]\w*)(\(|\s+|$)(.*)$", ln)
        if m and m.group(2) != "(":
            res.append((start + 1, m.group(1), m.group(3).strip()))
    return res


def fold(expr, defs, depth=0):
    """Evaluate a C integer expression; return int or None."""
    if depth > 8:
        return None
    e = expr.strip()
    if re.fullmatch(r'"(?:[^"\\]|\\.)*"', e) or "sizeof" in e or "?" in e:
        return None
    e = re.sub(r"\(\s*(?:unsigned\s+)?(?:char|short|int|long|u?int\d+_t|__u\d+|u\d+)\s*\)", "", e)
    e = re.sub(r"'\\x([0-9a-fA-F]+)'", lambda m: str(int(m.group(1), 16)), e)
    e = re.sub(r"'(.)'", lambda m: str(ord(m.group(1))), e)
    e = re.sub(r"\b(0[xX][0-9a-fA-F]+|\d+)[uUlL]+\b", r"\1", e)

    def sub_id(m):
        name = m.group(0)
        if re.fullmatch(r"0[xX][0-9a-fA-F]+", name):
            return name
        if name in defs:
            v = fold(defs[name], defs, depth + 1)
            return "None" if v is None else str(v)
        return "None"
    e = re.sub(r"\b0[xX][0-9a-fA-F]+\b|\b[A-Za-z_]\w*\b", sub_id, e)
    if "None" in e or not re.fullmatch(r"[0-9xXa-fA-F\s()<>|&~+\-*/%^]*", e):
        return None
    e = re.sub(r"\b0+(\d)", r"\1", e).replace("/", "//")
    try:
        v = eval(e, {"__builtins__": {}}, {})
    except Exception:
        return None
    return v if isinstance(v, int) else None


def hexval(v):
    return "0x%X" % v


def string_define_hex(val):
    m = re.fullmatch(r'"((?:[^"\\]|\\.)*)"', val.strip())
    if not m or not m.group(1):
        return None
    return "0x" + m.group(1).encode("latin-1", "replace").hex().upper()


# ------------------------------------------------------------------ extraction
def tag_ref(src, path, line):
    base = f"{src.name}:{path}:{line}"
    return base if src.tag == PINNED.get(src.name) else f"{base}@{src.tag}"


def absent_row(src, item, group, path, why=""):
    return dict(item=item, group=PREFIX[src.name] + group, value="", ref=f"{src.name}:{path}:0@{src.tag}", how="absent",
                notes=f"not present at {src.tag}" + (f": {why}" if why else ""))


def is_pinned(src):
    return src.tag == PINNED.get(src.name)


def extract(srcs, rows, checks):
    for (sname, path, group, rx, meaning) in DEFINES:
        check_time()
        src = srcs[sname]
        req = REQUIRED_FROM.get((sname, path))
        try:
            text, path = read_alt(src, path)
        except Missing:
            if not is_pinned(src) or (req and not at_or_after(src.tag, req)):
                rows.append(absent_row(src, path, group, path))
                continue
            raise
        defs_all = defines_pass1(text)
        defs = {}
        for _, n, v in defs_all:
            defs.setdefault(n, v)
        hits = [(ln, n, v) for ln, n, v in defs_all if re.fullmatch(rx, n)]
        raw = [l for l in text.split("\n") if re.match(r"\s*#\s*define\s+(?:%s)(?![\w(])" % rx, l)]
        checks.append((f"{sname}:{path}:{group}:{rx}", len(hits), len(raw)))
        if not hits:
            if not is_pinned(src):
                rows.append(absent_row(src, rx, group, path, "no #define matches"))
                continue
            raise Fail(f"{sname}@{src.tag}: {path}: no #define matches {rx} (group {group})")
        for ln, n, v in hits:
            val = fold(v, defs)
            value = hexval(val) if val is not None and val >= 0 else (string_define_hex(v) or "")
            note = f"{n} = {v}" + (f" ({meaning})" if meaning else "")
            if not value:
                note += " [not foldable to a number]"
            rows.append(dict(item=n, group=PREFIX[sname] + group, value=value, ref=tag_ref(src, path, ln), how="define", notes=note))
    for (sname, path, group, item, rx, allm, meaning, fixed) in LITERALS:
        check_time()
        src = srcs[sname]
        req = REQUIRED_FROM.get((sname, path))
        try:
            text, path = read_alt(src, path)
        except Missing:
            if not is_pinned(src) or (req and not at_or_after(src.tag, req)):
                rows.append(absent_row(src, item, group, path))
                continue
            raise
        lines = text.split("\n")
        found = [(i + 1, m.group(1)) for i, l in enumerate(lines) for m in re.finditer(rx, l)]
        total = len(re.findall(rx, text, flags=re.M))
        checks.append((f"{sname}:{path}:{item}", len(found), total))
        if not found:
            if not is_pinned(src):
                rows.append(absent_row(src, item, group, path, "no line matches"))
                continue
            raise Fail(f"{sname}@{src.tag}: {path}: no match for literal {item}: {rx}")
        for ln, cap in (found if allm else found[:1]):
            if re.fullmatch(r"0[xX][0-9a-fA-F]+|\d+", cap):
                value = hexval(int(cap, 0))
            else:
                value = fixed if (fixed or "").startswith("0x") else ""
            rows.append(dict(item=item, group=PREFIX[sname] + group, value=value, ref=tag_ref(src, path, ln), how="literal",
                             notes=f"{meaning}; line: {lines[ln - 1].strip()[:90]}"))


def extract_codepages(srcs, rows, checks):
    lx = srcs["linux"]
    files = [f for f in lx.ls("fs/nls") if f.endswith(".c")]
    n_tables = n_reg = 0
    for f in files:
        check_time()
        path = "fs/nls/" + f
        text = lx.read(path)
        if f != "nls_base.c":
            n_reg += len(re.findall(r"\bregister_nls\s*\(", text))
        for i, l in enumerate(text.split("\n")):
            m = re.match(r'\s*\.charset\s*=\s*"([^"]*)"', l)
            if m:
                if f == "nls_base.c":
                    note = "built-in default table (always present, not a module)"
                else:
                    n_tables += 1
                    note = "NLS table registered by " + f
                rows.append(dict(item=m.group(1), group="nls", value=f, ref=tag_ref(lx, path, i + 1), how="nls-table", notes=note))
    checks.append(("linux:fs/nls:tables-vs-register_nls", n_tables, n_reg))
    kc, kpath = read_alt(lx, "fs/fat/Kconfig")
    got = 0
    for sym, item in (("FAT_DEFAULT_CODEPAGE", "default-codepage"), ("FAT_DEFAULT_IOCHARSET", "default-iocharset")):
        m = re.search(r"^config %s\b.*?^\s*default\s+(\"[^\"]*\"|\d+)" % sym, kc, flags=re.M | re.S)
        if not m:
            raise Fail(f"linux@{lx.tag}: fs/fat/Kconfig: no default for {sym}")
        ln = kc[:m.start(1)].count("\n") + 1
        rows.append(dict(item=item, group="default", value=m.group(1).strip('"'), ref=tag_ref(lx, kpath, ln), how="kconfig",
                         notes=f"Kconfig {sym}"))
        got += 1
    checks.append((f"linux:{kpath}:defaults", got, len(re.findall(r"^config FAT_DEFAULT_(?:CODEPAGE|IOCHARSET)\b", kc, flags=re.M))))
    ds = srcs["dosfstools"]
    try:
        ch = ds.read("src/charconv.h")
        cc = ds.read("src/charconv.c")
    except Missing:
        if at_or_after(ds.tag, REQUIRED_FROM[("dosfstools", "src/charconv.h")]):
            raise
        rows.append(absent_row(ds, "code pages", "nls", "src/charconv.c"))
        ch = cc = None
    if ch is not None:
        m = re.search(r"#define DEFAULT_DOS_CODEPAGE\s+(\d+)", ch)
        if not m:
            raise Fail("dosfstools: DEFAULT_DOS_CODEPAGE not found")
        rows.append(dict(item="default-codepage", group="dosfstools:default", value=m.group(1), ref=tag_ref(ds, "src/charconv.h", ch[:m.start()].count("\n") + 1), how="define", notes="DEFAULT_DOS_CODEPAGE"))
        tabs = re.findall(r"static const wchar_t (cp\d+)_table\[", cc)
        iconv_only = not tabs and not is_pinned(ds) and re.search(r"\biconv_open\s*\(", cc)
        if iconv_only:
            # handled older form (dosfstools v3.0.x): the code page is converted by iconv only, no built-in table
            rows.append(absent_row(ds, "built-in code page tables", "builtin", "src/charconv.c", "charconv.c converts with iconv_open only"))
            ln = cc[:iconv_only.start()].count("\n") + 1
            rows.append(dict(item="iconv_open", group="dosfstools:iconv", value="src/charconv.c", ref=tag_ref(ds, "src/charconv.c", ln), how="iconv", notes="code page converted by iconv_open only (no built-in table)"))
        elif not tabs:
            raise Fail("dosfstools: no built-in cp table in charconv.c")
        for t in tabs:
            ln = cc[:cc.index(f"{t}_table[")].count("\n") + 1
            rows.append(dict(item=t, group="dosfstools:builtin", value="src/charconv.c", ref=tag_ref(ds, "src/charconv.c", ln), how="table", notes="built-in code page table (wchar_t[128])"))
        m = re.search(r'"CP%d"', cc)
        if not m and not iconv_only:
            raise Fail("dosfstools: charconv.c has no CP%d iconv name")
        if m:
            rows.append(dict(item="CP%d", group="dosfstools:iconv", value="src/charconv.c", ref=tag_ref(ds, "src/charconv.c", cc[:m.start()].count("\n") + 1), how="iconv", notes="iconv name format: any CP<n> the C library knows"))
        checks.append(("dosfstools:charconv.c:tables", len(tabs), len(re.findall(r"\bwchar_t\s+cp\d+_table\s*\[\s*128\s*\]", cc))))
    mt = srcs["mtools"]
    cp = mt.read("codepages.c")
    nums = []
    for i, l in enumerate(cp.split("\n")):
        m = re.match(r"\s*\{\s*(\d+),\s*$", l)
        if m:
            nums.append(m.group(1))
            rows.append(dict(item="cp" + m.group(1), group="mtools:table", value="codepages.c", ref=tag_ref(mt, "codepages.c", i + 1), how="table", notes=f"code page {m.group(1)} table in codepages[]"))
    if not nums:
        raise Fail("mtools: codepages.c has no table rows")
    checks.append(("mtools:codepages.c:rows", len(nums), len(re.findall(r"^\s*\{\s*\d+,\s*$", cp, flags=re.M))))
    cs = mt.read("charsetConv.c")
    for m in re.finditer(r"codepage = (\d+);", cs):
        rows.append(dict(item="default-codepage", group="mtools:default", value=m.group(1), ref=tag_ref(mt, "charsetConv.c", cs[:m.start()].count("\n") + 1), how="literal", notes="codepage used when none is given (built-in table build)"))
    if "CP%d" not in cs:
        raise Fail("mtools: charsetConv.c has no CP%d iconv name")
    rows.append(dict(item="CP%d", group="mtools:iconv", value="charsetConv.c", ref=tag_ref(mt, "charsetConv.c", cs[:cs.index("CP%d")].count("\n") + 1), how="iconv", notes="iconv name format when built with iconv"))


# ------------------------------------------------------------------ main
def write(path, rows):
    seen = {}
    for r in rows:
        r["key"] = f"{r['item']}|{r['group']}|{r['value']}"
        seen.setdefault(r["key"], r)
    out = sorted(seen.values(), key=lambda r: (r["group"], r["item"], r["value"]))
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("item\tgroup\tvalue\tkey\tref\thow\tnotes\n")
        for r in out:
            f.write("\t".join(str(r[c]).replace("\t", " ").replace("\n", " ") for c in ("item", "group", "value", "key", "ref", "how", "notes")) + "\n")
    return len(out)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--src-root", default=os.environ.get("CORPUS_SRC") or os.path.join(os.path.expanduser("~"), ".cache", "corpus-src"))
    ap.add_argument("--repo-root", default=".")
    ap.add_argument("--out")
    ap.add_argument("--out-codepages")
    ap.add_argument("--out-dir")
    ap.add_argument("--at-tag", default="")
    a = ap.parse_args()
    if a.out_dir:
        a.out = a.out or os.path.join(a.out_dir, "constants.tsv")
        a.out_codepages = a.out_codepages or os.path.join(a.out_dir, "code-pages.tsv")
    if not (a.out and a.out_codepages):
        ap.error("--out and --out-codepages (or --out-dir) are required")
    tags = dict(DEFAULT_TAGS)
    sj = os.path.join(a.repo_root, "catalog", "fat", "sources.json")
    if os.path.isfile(sj):
        for s in json.load(open(sj, encoding="utf-8")).get("sources", []):
            if s["name"] in tags:
                tags[s["name"]] = s.get("tag") or s.get("version") or tags[s["name"]]
    PINNED.update(tags)
    over = {}
    for part in filter(None, a.at_tag.split(",")):
        if "=" in part:
            k, v = part.split("=", 1)
            if k not in tags:
                raise Fail(f"--at-tag: unknown source {k}")
            over[k] = v
        else:
            for k in tags:
                over[k] = part
    tags.update(over)
    srcs = {n: Source(a.src_root, n, t) for n, t in tags.items()}
    rows, crows, checks = [], [], []
    extract(srcs, rows, checks)
    extract_codepages(srcs, crows, checks)
    bad = [(k, x, y) for k, x, y in checks if x != y]
    for k, x, y in bad:
        print(f"SELF-CHECK MISMATCH {k}: pass1={x} pass2={y}", file=sys.stderr)
    if bad:
        return 1
    for s, mn in MIN_ROWS.items():
        pre = PREFIX[s]
        n = sum(1 for r in rows if (r["group"].startswith(pre) if pre else ":" not in r["group"]) and r["how"] != "absent")
        if n < mn and tags[s] == PINNED[s]:
            print(f"too few rows for {s}: {n} < {mn}", file=sys.stderr)
            return 1
    n1 = write(a.out, rows)
    n2 = write(a.out_codepages, crows)
    print(f"constants: {n1} rows -> {a.out}; code-pages: {n2} rows -> {a.out_codepages}; {len(checks)} self-checks agree")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Fail as e:
        print(f"ERROR: {e}", file=sys.stderr)
        sys.exit(1)
