#!/usr/bin/env python3
"""Anchor list: on-disk structs and constants of the shared code ext4 calls.

Covers fscrypt (context and uapi policy), fs-verity descriptor, quota v2 and quota tree,
POSIX ACL xattr, xattr name prefixes and the unicode/casefold version table, in the Linux
kernel, plus the e2fsprogs counterparts (group prefix "e2fsprogs:").

Run (Git Bash or any shell; needs the venv with libclang, see tools/corpus/requirements.txt):

    ~/.venvs/corpus/bin/python -I .claude/skills/corpus-ext4/scripts/anchors/struct_fields_shared.py \
        --src-root ~/.cache/corpus-src --out struct-fields-shared.tsv [--at-tag TAG | NAME=TAG,NAME=TAG]

Windows: ~/.venvs/corpus/Scripts/python instead of bin/python.

Arguments:
    --src-root       root of the source trees (default $CORPUS_SRC or ~/.cache/corpus-src);
                     trees are read at <root>/<name>/<tag>; when that directory does not
                     exist the files are read with `git show <tag>:<path>` from any git
                     checkout found under <root>/<name>/.
    --linux-tag      default v7.3
    --e2fsprogs-tag  default v1.47.4
    --out            TSV to write: item group value key ref how notes (key = item|group|value, unique). A struct field
                     row has value OFFSET:SIZE in bytes (SIZE 0 for a flexible array member); the row `struct NAME` /
                     `union NAME` has the sizeof as value; constants have the macro value.
    --at-tag         TAG, or NAME=TAG[,NAME=TAG] (NAME linux or e2fsprogs): run at that release (a bare TAG applies to
                     each source that has it); refs then carry @TAG. An input declared in REQUIRED_FROM and missing before
                     its tag gives one "not present at <tag>" row; from its tag on, or when not declared, it fails.

How: constants (#define lines) are read by a text pass (how = text-only). Struct and union
fields and the utf8_normalization enum are read by libclang (how = parsed); each header is
parsed alone, with a small typedef prelude, in a child process with a 60 s limit; the whole
run has a 600 s limit. A second, independent text pass of each struct body checks the field
names, the sizes and, for the quota structs, the sizes the source states.

Exit status is non-zero (and no TSV is written) on any missing file, struct, enum, table or
define, any parse failure or timeout, and any self-check mismatch.
"""
import argparse
import json
import os
import re
import subprocess
import sys
import time

PER_FILE_LIMIT = 60
TOTAL_LIMIT = 600

PRELUDE = r"""
typedef unsigned char u8, __u8;
typedef signed char s8, __s8;
typedef unsigned short u16, __u16, __le16, __be16;
typedef signed short s16, __s16;
typedef unsigned int u32, __u32, __le32, __be32;
typedef signed int s32, __s32;
typedef unsigned long long u64, __u64, __le64, __be64;
typedef signed long long s64, __s64;
typedef unsigned char u_int8_t;
typedef unsigned short u_int16_t;
typedef unsigned int u_int32_t;
typedef unsigned long long u_int64_t;
#define __GNUC_PREREQ(a, b) 0
"""

# --------------------------------------------------------------------------------------
# What to extract.  (source, path, kind, name, group)  kind: struct | union | typedef
# deps: files whose text is placed before the main file so array sizes resolve.
# --------------------------------------------------------------------------------------
L = "linux"
E = "e2fsprogs"

STRUCTS = [
    (L, "fs/crypto/fscrypt_private.h", "struct", "fscrypt_context_v1", "fscrypt_context_v1"),
    (L, "fs/crypto/fscrypt_private.h", "struct", "fscrypt_context_v2", "fscrypt_context_v2"),
    (L, "fs/crypto/fscrypt_private.h", "union", "fscrypt_context", "fscrypt_context"),
    (L, "include/uapi/linux/fscrypt.h", "struct", "fscrypt_policy_v1", "fscrypt_policy_v1"),
    (L, "include/uapi/linux/fscrypt.h", "struct", "fscrypt_policy_v2", "fscrypt_policy_v2"),
    (L, "include/uapi/linux/fsverity.h", "struct", "fsverity_descriptor", "fsverity_descriptor"),
    (L, "fs/quota/quotaio_v2.h", "struct", "v2_disk_dqheader", "v2_disk_dqheader"),
    (L, "fs/quota/quotaio_v2.h", "struct", "v2_disk_dqinfo", "v2_disk_dqinfo"),
    (L, "fs/quota/quotaio_v2.h", "struct", "v2r0_disk_dqblk", "v2r0_disk_dqblk"),
    (L, "fs/quota/quotaio_v2.h", "struct", "v2r1_disk_dqblk", "v2r1_disk_dqblk"),
    (L, "fs/quota/quota_tree.h", "struct", "qt_disk_dqdbheader", "qt_disk_dqdbheader"),
    (L, "include/uapi/linux/posix_acl_xattr.h", "struct", "posix_acl_xattr_entry", "posix_acl_xattr_entry"),
    (L, "include/uapi/linux/posix_acl_xattr.h", "struct", "posix_acl_xattr_header", "posix_acl_xattr_header"),
    (E, "lib/ext2fs/ext2_fs.h", "struct", "ext4_encryption_policy", "e2fsprogs:ext4_encryption_policy"),
    (E, "lib/ext2fs/ext2_fs.h", "struct", "ext4_encryption_key", "e2fsprogs:ext4_encryption_key"),
    (E, "lib/support/quotaio_v2.h", "struct", "v2_disk_dqheader", "e2fsprogs:v2_disk_dqheader"),
    (E, "lib/support/quotaio_v2.h", "struct", "v2_disk_dqinfo", "e2fsprogs:v2_disk_dqinfo"),
    (E, "lib/support/quotaio_v2.h", "struct", "v2r0_disk_dqblk", "e2fsprogs:v2r0_disk_dqblk"),
    (E, "lib/support/quotaio_v2.h", "struct", "v2r1_disk_dqblk", "e2fsprogs:v2r1_disk_dqblk"),
    (E, "lib/support/quotaio_tree.h", "struct", "qt_disk_dqdbheader", "e2fsprogs:qt_disk_dqdbheader"),
    (E, "lib/ext2fs/ext4_acl.h", "typedef", "ext4_acl_entry", "e2fsprogs:ext4_acl_entry"),
    (E, "lib/ext2fs/ext4_acl.h", "typedef", "ext4_acl_entry_short", "e2fsprogs:ext4_acl_entry_short"),
    (E, "lib/ext2fs/ext4_acl.h", "typedef", "ext4_acl_header", "e2fsprogs:ext4_acl_header"),
    (E, "lib/ext2fs/ext4_acl.h", "typedef", "posix_acl_xattr_entry", "e2fsprogs:posix_acl_xattr_entry"),
    (E, "lib/ext2fs/ext4_acl.h", "typedef", "posix_acl_xattr_header", "e2fsprogs:posix_acl_xattr_header"),
]

# ---- older releases (linux v2.6.28 on, e2fsprogs v1.41.0 on) -----------------------------------------
# Old forms of the same things. Entries here are optional: a form that is not in the tree is skipped (silently,
# the current-form entry reports what it could not find).
OLD_STRUCTS = [
    # quota v2 before the r0/r1 split (v2.6.2x)
    (L, "fs/quota/quotaio_v2.h", "struct", "v2_disk_dqblk", "v2_disk_dqblk"),
    # fscrypt before the v1/v2 split (v4.6 to v5.3): one struct fscrypt_context in fs/crypto, one fscrypt_policy
    # in include/uapi/linux/fs.h (include/linux/fscrypto.h before that)
    (L, "fs/crypto/fscrypt_private.h", "struct", "fscrypt_context", "fscrypt_context"),
    (L, "include/linux/fscrypto.h", "struct", "fscrypt_context", "fscrypt_context"),
    (L, "include/uapi/linux/fs.h", "struct", "fscrypt_policy", "fscrypt_policy"),
    (L, "include/linux/fscrypto.h", "struct", "fscrypt_policy", "fscrypt_policy"),
]
OLD_DEFINES = [
    (L, "include/uapi/linux/fs.h",
     r"FS_(?:KEY_DESCRIPTOR_SIZE|POLICY_FLAGS?_\w+|ENCRYPTION_MODE_\w+|KEY_DESC_PREFIX\w*|MAX_KEY_SIZE)",
     "FS_ENCRYPTION_legacy"),
]
# Alternative paths of a file that moved (first existing one is read).
ALT_PATHS = {
    (L, "fs/quota/quotaio_v2.h"): ["include/linux/quotaio_v2.h"],
    (L, "include/uapi/linux/posix_acl_xattr.h"): ["include/linux/posix_acl_xattr.h"],
    (L, "include/uapi/linux/posix_acl.h"): ["include/linux/posix_acl.h"],
    (L, "include/uapi/linux/xattr.h"): ["include/linux/xattr.h"],
    (L, "fs/unicode/utf8data.c_shipped"): ["fs/unicode/utf8data.h_shipped"],
    (E, "lib/support/quotaio_v2.h"): ["lib/quota/quotaio_v2.h"],
    (E, "lib/support/quotaio_tree.h"): ["lib/quota/quotaio_tree.h"],
    (E, "lib/support/quotaio.h"): ["lib/quota/quotaio.h"],
}
# Inputs that did not exist yet at the oldest supported releases (or do not at some later ones), with the release from
# which each exists (checked with git against the tags of both repositories; for a file with an older location in ALT_PATHS,
# the release from which either location exists). Keys are (source, file), (source, struct/enum/constant name) or
# (source, constant group). Before its release an input gives one "not present at <tag>" row; from it on a missing input
# fails, and so does any missing input that is not declared here.
REQUIRED_FROM = {
    (L, "fs/crypto/fscrypt_private.h"): "v4.10", (L, "include/uapi/linux/fscrypt.h"): "v5.4",
    (L, "include/uapi/linux/fsverity.h"): "v5.4", (L, "fs/quota/quotaio_v2.h"): "v2.6.28",
    (L, "fs/quota/quota_tree.h"): "v2.6.30", (L, "include/uapi/linux/posix_acl_xattr.h"): "v2.6.28",
    (L, "include/uapi/linux/posix_acl.h"): "v2.6.28", (L, "include/linux/unicode.h"): "v5.2",
    (L, "fs/unicode/utf8data.c_shipped"): "v5.2",
    (E, "lib/support/quotaio_v2.h"): "v1.42", (E, "lib/support/quotaio_tree.h"): "v1.42",
    (E, "lib/support/quotaio.h"): "v1.42", (E, "lib/ext2fs/ext4_acl.h"): "v1.43.4", (E, "lib/e2p/encoding.c"): "v1.45.0",
    (L, "fscrypt_context_v1"): "v5.4", (L, "fscrypt_context_v2"): "v5.4", (L, "fscrypt_context"): "v5.4",
    (L, "fscrypt_policy_v1"): "v5.4", (L, "fscrypt_policy_v2"): "v5.4", (L, "fsverity_descriptor"): "v5.4",
    (E, "ext4_encryption_policy"): "v1.43", (E, "ext4_encryption_key"): "v1.43",
    (L, "utf8_normalization"): "v5.17", (L, "FSCRYPT_MODE_AES_256_HCTR2"): "v6.0", (L, "UNICODE_AGE"): "v5.17",
    (L, "UTF8_LATEST"): "v6.13", (L, "XATTR_SYSTEM_PREFIX"): "v2.6.28",
    (E, "EXT4_ENC_UTF8_12_1"): "v1.45.1", (E, "EXT4_ENC_STRICT_MODE_FL"): "v1.45.0",
    (E, "EXT4_ENCRYPTION_MODE_AES_256_XTS"): "v1.43",
    (L, "XATTR_POSIX_ACL"): "v3.2", (L, "FSCRYPT_POLICY_FLAG"): "v5.4",
    (E, "e2fsprogs:EXT4_ENC"): "v1.45.0", (E, "e2fsprogs:EXT4_ENCRYPTION_MODE"): "v1.43",
    (E, "e2fsprogs:EXT4_KEY_SIZE"): "v1.43", (E, "e2fsprogs:EXT4_PASSWORD"): "v1.43",
    # the quota structs and macros of later forms (before: the older form in OLD_STRUCTS, or nothing)
    (L, "v2r0_disk_dqblk"): "v2.6.33", (L, "v2r1_disk_dqblk"): "v2.6.33",
    (E, "v2r0_disk_dqblk"): "v1.46.5",      # lib/support/quotaio_v2.h has none from v1.43 to v1.46.4
    (E, "INITQMAGICS"): "v1.42.4", (E, "e2fsprogs:quotaio"): "v1.42.4",
    (E, "V2_VERSION_R0"): "v1.46.5", (E, "V2_VERSION_R1"): "v1.46.5",
    (L, "FSCRYPT_CONTEXT_V"): "v5.4", (L, "FSCRYPT_CONTEXT_V1"): "v5.4", (L, "FSCRYPT_CONTEXT_V2"): "v5.4",
}
LATE_FILES = {k for k in REQUIRED_FROM if "/" in k[1]}

DEPS = {
    (L, "fs/crypto/fscrypt_private.h"): [(L, "include/uapi/linux/fscrypt.h")],
    (E, "lib/ext2fs/ext2_fs.h"): [],
}

ENUMS = [
    (L, "include/linux/unicode.h", "utf8_normalization", "utf8_normalization"),
]

# Constants: (source, path, name regex, group function or string)
# Each regex is matched against the whole macro name.
DEFINES = [
    (L, "fs/crypto/fscrypt_private.h", r"FSCRYPT_CONTEXT_V\d+", "FSCRYPT_CONTEXT_V"),
    (L, "fs/crypto/fscrypt_private.h", r"FSCRYPT_FILE_NONCE_SIZE", "FSCRYPT_CONTEXT_V"),
    (L, "include/uapi/linux/fscrypt.h", r"FSCRYPT_MODE_\w+", "FSCRYPT_MODE"),
    (L, "include/uapi/linux/fscrypt.h", r"FSCRYPT_POLICY_V\d+", "FSCRYPT_POLICY_V"),
    (L, "include/uapi/linux/fscrypt.h", r"FSCRYPT_POLICY_FLAGS?_\w+", "FSCRYPT_POLICY_FLAG"),
    (L, "include/uapi/linux/fscrypt.h", r"FSCRYPT_KEY_\w+|FSCRYPT_MAX_KEY_SIZE", "FSCRYPT_KEY"),
    (L, "include/uapi/linux/fscrypt.h", r"FSCRYPT_ADD_KEY_FLAG_\w+", "FSCRYPT_ADD_KEY_FLAG"),
    (L, "include/uapi/linux/fscrypt.h",
     r"FS_(?:KEY_DESCRIPTOR_SIZE|POLICY_FLAGS?_\w+|ENCRYPTION_MODE_\w+|KEY_DESC_PREFIX\w*|MAX_KEY_SIZE)",
     "FS_ENCRYPTION_legacy"),
    (L, "include/uapi/linux/fsverity.h", r"FS_VERITY_HASH_ALG_\w+", "FS_VERITY_HASH_ALG"),
    (L, "fs/quota/quotaio_v2.h", r"V2_DQINFOOFF|V2_DQBLKSIZE_BITS", "quota_v2"),
    (L, "fs/quota/quota_tree.h", r"QT_\w+", "quota_tree"),
    (L, "include/uapi/linux/posix_acl_xattr.h", r"POSIX_ACL_XATTR_VERSION", "POSIX_ACL_XATTR"),
    (L, "include/uapi/linux/posix_acl_xattr.h", r"ACL_UNDEFINED_ID", "ACL_ID"),
    (L, "include/uapi/linux/posix_acl.h", r"ACL_UNDEFINED_ID", "ACL_ID"),
    (L, "include/uapi/linux/posix_acl.h", r"ACL_TYPE_\w+", "ACL_TYPE"),
    (L, "include/uapi/linux/posix_acl.h", r"ACL_(?:USER_OBJ|USER|GROUP_OBJ|GROUP|MASK|OTHER)", "ACL_TAG"),
    (L, "include/uapi/linux/posix_acl.h", r"ACL_(?:READ|WRITE|EXECUTE)", "ACL_PERM"),
    (L, "include/uapi/linux/xattr.h", r"XATTR_\w+_PREFIX", "XATTR_PREFIX"),
    (L, "include/uapi/linux/xattr.h", r"XATTR_POSIX_ACL_\w+", "XATTR_POSIX_ACL"),
    (L, "include/linux/unicode.h", r"UNICODE_\w+|UTF8_LATEST", "UNICODE_AGE"),
    (E, "lib/ext2fs/ext2_fs.h", r"EXT4_ENC_\w+", "e2fsprogs:EXT4_ENC"),
    (E, "lib/ext2fs/ext2_fs.h", r"EXT4_ENCRYPTION_MODE_\w+", "e2fsprogs:EXT4_ENCRYPTION_MODE"),
    (E, "lib/ext2fs/ext2_fs.h",
     r"EXT4_AES_\w+_KEY_SIZE|EXT4_MAX_KEY_SIZE|EXT4_KEY_DESCRIPTOR_SIZE|EXT4_CRYPTO_BLOCK_SIZE",
     "e2fsprogs:EXT4_KEY_SIZE"),
    (E, "lib/ext2fs/ext2_fs.h", r"EXT4_MAX_PASSPHRASE_SIZE|EXT4_MAX_SALT_SIZE|EXT4_PBKDF2_ITERATIONS",
     "e2fsprogs:EXT4_PASSWORD"),
    (E, "lib/support/quotaio_v2.h", r"V2_\w+", "e2fsprogs:quota_v2"),
    (E, "lib/support/quotaio_tree.h", r"QT_\w+", "e2fsprogs:quota_tree"),
    (E, "lib/support/quotaio.h", r"QUOTABLOCK_\w+|QFMT_VFS_\w+", "e2fsprogs:quotaio"),
    (E, "lib/ext2fs/ext4_acl.h", r"EXT4_ACL_VERSION|POSIX_ACL_XATTR_VERSION", "e2fsprogs:ACL_VERSION"),
    (E, "lib/ext2fs/ext4_acl.h", r"ACL_UNDEFINED_ID", "e2fsprogs:ACL_ID"),
    (E, "lib/ext2fs/ext4_acl.h", r"ACL_TYPE_\w+", "e2fsprogs:ACL_TYPE"),
    (E, "lib/ext2fs/ext4_acl.h", r"ACL_(?:UNDEFINED_TAG|USER_OBJ|USER|GROUP_OBJ|GROUP|MASK|OTHER)",
     "e2fsprogs:ACL_TAG"),
]

# Names that must be among the extracted constants, or the run fails.
REQUIRED_DEFINES = {
    (L, "include/uapi/linux/fscrypt.h"): ["FSCRYPT_MODE_AES_256_XTS", "FSCRYPT_MODE_AES_256_HCTR2",
                                          "FSCRYPT_POLICY_V1", "FSCRYPT_POLICY_V2",
                                          "FSCRYPT_POLICY_FLAG_DIRECT_KEY", "FSCRYPT_KEY_DESCRIPTOR_SIZE",
                                          "FSCRYPT_KEY_IDENTIFIER_SIZE"],
    (L, "fs/crypto/fscrypt_private.h"): ["FSCRYPT_CONTEXT_V1", "FSCRYPT_CONTEXT_V2"],
    (L, "include/uapi/linux/fsverity.h"): ["FS_VERITY_HASH_ALG_SHA256", "FS_VERITY_HASH_ALG_SHA512"],
    (L, "fs/quota/quotaio_v2.h"): ["V2_DQINFOOFF", "V2_DQBLKSIZE_BITS"],
    (L, "fs/quota/quota_tree.h"): ["QT_TREEOFF"],
    (L, "include/uapi/linux/posix_acl_xattr.h"): ["POSIX_ACL_XATTR_VERSION"],
    (L, "include/uapi/linux/posix_acl.h"): ["ACL_USER_OBJ", "ACL_MASK", "ACL_TYPE_ACCESS", "ACL_READ"],
    (L, "include/uapi/linux/xattr.h"): ["XATTR_USER_PREFIX", "XATTR_TRUSTED_PREFIX", "XATTR_SECURITY_PREFIX",
                                        "XATTR_SYSTEM_PREFIX"],
    (L, "include/linux/unicode.h"): ["UNICODE_AGE", "UTF8_LATEST"],
    (E, "lib/ext2fs/ext2_fs.h"): ["EXT4_ENC_UTF8_12_1", "EXT4_ENC_STRICT_MODE_FL",
                                  "EXT4_ENCRYPTION_MODE_AES_256_XTS"],
    (E, "lib/support/quotaio_v2.h"): ["V2_VERSION_R0", "V2_VERSION_R1"],
    (E, "lib/support/quotaio_tree.h"): ["QT_TREEOFF", "QT_TREEDEPTH"],
    (E, "lib/ext2fs/ext4_acl.h"): ["EXT4_ACL_VERSION", "POSIX_ACL_XATTR_VERSION"],
}

# Macro lists whose entries carry a trailing /* TYPE */ comment: (source, path, macro, group)
MACRO_LISTS = [
    (L, "fs/quota/quotaio_v2.h", "V2_INITQMAGICS", "quota_v2"),
    (L, "fs/quota/quotaio_v2.h", "V2_INITQVERSIONS", "quota_v2"),
    (E, "lib/support/quotaio.h", "INITQMAGICS", "e2fsprogs:quotaio"),
]

AGETAB = (L, "fs/unicode/utf8data.c_shipped", "utf8agetab", "utf8agetab")
ENCMAP = (E, "lib/e2p/encoding.c", "ext4_encoding_map", "e2fsprogs:ext4_encoding_map")

# Sizes the source itself states (self-check).
QUOTA_SIZE_STATEMENT = (L, "fs/quota/quota_tree.h")


class Fail(Exception):
    pass


class Missing(Fail):
    """A file that is not in the tree at the tag."""


# --------------------------------------------------------------------------------------
# Source access
# --------------------------------------------------------------------------------------
class Sources:
    def __init__(self, root, tags):
        self.root = root
        self.tags = tags
        self.cache = {}

    def tree(self, name):
        return os.path.join(self.root, name, self.tags[name])

    def checkout(self, name):
        co = find_checkout(self.root, name, self.tags[name])
        if co is None:
            raise Fail("no git checkout of %s under %s has tag %s" % (name, self.root, self.tags[name]))
        return co

    def exists(self, name, path):
        """True when the file is in the tree (or at the tag of the git checkout)."""
        tree = self.tree(name)
        if os.path.isfile(os.path.join(tree, path)):
            return True
        if os.path.isdir(tree) and not os.path.exists(os.path.join(tree, ".git")):
            return False
        co = self.checkout(name)
        r = subprocess.run(["git", "-C", co, "cat-file", "-e", "%s:%s" % (self.tags[name], path)], capture_output=True)
        return r.returncode == 0

    def read(self, name, path):
        key = (name, path)
        if key in self.cache:
            return self.cache[key]
        tree = self.tree(name)
        full = os.path.join(tree, path)
        if os.path.isfile(full):
            with open(full, "rb") as f:
                data = f.read()
        elif os.path.isdir(tree) and not os.path.exists(os.path.join(tree, ".git")):
            raise Missing("expected file missing: %s:%s at %s" % (name, path, self.tags[name]))
        else:
            co = self.checkout(name)
            r = subprocess.run(["git", "-C", co, "show", "%s:%s" % (self.tags[name], path)],
                               capture_output=True)
            if r.returncode != 0:
                err = r.stderr.decode("utf-8", "replace").strip()
                gone = "does not exist in" in err or "exists on disk, but not in" in err
                raise (Missing if gone else Fail)("git show %s:%s failed in %s: %s" % (self.tags[name], path, co, err))
            data = r.stdout
        text = data.decode("utf-8", "replace").replace("\r\n", "\n")
        self.cache[key] = text
        return text


# --------------------------------------------------------------------------------------
# Text helpers
# --------------------------------------------------------------------------------------
def strip_comments(text):
    """Remove C comments, keeping newlines so line numbers stay."""
    out = []
    i = 0
    n = len(text)
    while i < n:
        c = text[i]
        if c == "/" and i + 1 < n and text[i + 1] == "*":
            j = text.find("*/", i + 2)
            if j < 0:
                raise Fail("unterminated comment")
            out.append(re.sub(r"[^\n]", " ", text[i:j + 2]))
            i = j + 2
        elif c == "/" and i + 1 < n and text[i + 1] == "/":
            j = text.find("\n", i)
            if j < 0:
                j = n
            out.append(" " * (j - i))
            i = j
        elif c == '"':
            j = i + 1
            while j < n and text[j] != '"':
                j += 2 if text[j] == "\\" else 1
            out.append(text[i:j + 1])
            i = j + 1
        else:
            out.append(c)
            i += 1
    return "".join(out)


def logical_defines(text):
    """Yield (line, name, params, body) for every #define, joining continuation lines."""
    clean = strip_comments(text)
    lines = clean.split("\n")
    i = 0
    while i < len(lines):
        m = re.match(r"^[ \t]*#[ \t]*define[ \t]+(\w+)(\([^)]*\))?[ \t]*(.*)$", lines[i])
        if m:
            start = i
            body = m.group(3)
            while body.rstrip().endswith("\\") and i + 1 < len(lines):
                body = body.rstrip()[:-1] + " " + lines[i + 1].strip()
                i += 1
            yield start + 1, m.group(1), m.group(2) or "", " ".join(body.split())
        i += 1


def tsv_clean(s):
    return " ".join(str(s).replace("\t", " ").split())


def eval_int(expr, defs, depth=0):
    """Evaluate a C integer constant expression made of literals, shifts and known names."""
    if depth > 20:
        raise Fail("macro recursion: %s" % expr)
    e = re.sub(r"\bUNICODE_AGE\s*\(([^,()]+),([^,()]+),([^,()]+)\)",
               r"((\1)<<UNICODE_MAJ_SHIFT|(\2)<<UNICODE_MIN_SHIFT|(\3))", expr)
    e = re.sub(r"\b(0[xX][0-9a-fA-F]+|\d+)[uUlL]+\b", r"\1", e)
    e = re.sub(r"\(\s*(?:__u\d+|u\d+|id_t|unsigned int|unsigned)\s*\)", "", e)

    def sub(m):
        name = m.group(0)
        if name in defs:
            return "(%s)" % eval_int(defs[name], defs, depth + 1)
        raise Fail("unknown name %s in %s" % (name, expr))
    e = re.sub(r"\b[A-Za-z_]\w*\b", lambda m: m.group(0) if re.fullmatch(r"0[xX][0-9a-fA-F]+", m.group(0)) else sub(m), e)
    if not re.fullmatch(r"[0-9a-fA-FxX\s()+\-*<>|&~]*", e):
        raise Fail("cannot evaluate %r" % expr)
    return eval(e, {"__builtins__": {}}, {})  # restricted charset checked above


def defs_of(text):
    d = {}
    for _, name, params, body in logical_defines(text):
        if not params and body:
            d[name] = body
    return d


# --------------------------------------------------------------------------------------
# libclang worker (runs in a child process)
# --------------------------------------------------------------------------------------
def worker_main():
    req = json.load(sys.stdin)
    import clang.cindex as ci
    index = ci.Index.create()
    nl = chr(10)
    prefix = PRELUDE + nl
    for dep in req["deps"]:
        prefix += dep["text"].rstrip(nl) + nl
    offset = prefix.count(nl)
    vname = "virtual-root-none/main.h"
    args = ["-x", "c-header", "-nostdinc", "-ffreestanding", "-fsyntax-only", "-ferror-limit=0",
            "-Wno-everything", "-D__KERNEL__=1"]
    tu = index.parse(vname, args=args, unsaved_files=[(vname, prefix + req["text"])],
                     options=ci.TranslationUnit.PARSE_DETAILED_PROCESSING_RECORD)
    result = {"structs": {}, "enums": {}, "errors_in_targets": []}
    wanted = {(w["kind"], w["name"]) for w in req["want"]}
    wanted_enums = set(req["enums"])
    diags = [(d.location.file.name if d.location.file else "", d.location.line, d.severity, d.spelling)
             for d in tu.diagnostics if d.severity >= ci.Diagnostic.Error]

    def in_main(cur):
        f = cur.location.file
        return f is not None and f.name == vname and cur.location.line > offset

    def fields_of(rec_type, base):
        rows = []
        for f in rec_type.get_fields():
            ft = f.type
            off = f.get_field_offsetof()
            sz = ft.get_size()
            if ft.kind == ci.TypeKind.INCOMPLETEARRAY:
                sz = 0  # flexible array member
            decl = ft.get_declaration()
            if f.spelling == "" and decl.kind in (ci.CursorKind.STRUCT_DECL, ci.CursorKind.UNION_DECL):
                rows.extend(fields_of(ft, base + (off if off >= 0 else 0)))
                continue
            if off < 0:
                raise RuntimeError("no offset for field %s" % f.spelling)
            if f.is_bitfield():
                raise RuntimeError("bit-field %s: its size is not whole bytes" % f.spelling)
            rows.append({"name": f.spelling, "offset": base + off // 8, "size": sz,
                         "type": ft.spelling, "line": f.location.line - offset,
                         "bits": f.is_bitfield()})
        return rows

    def visit(cur):
        for c in cur.get_children():
            if not in_main(c):
                continue
            if c.kind in (ci.CursorKind.STRUCT_DECL, ci.CursorKind.UNION_DECL) and c.is_definition():
                kind = "struct" if c.kind == ci.CursorKind.STRUCT_DECL else "union"
                if (kind, c.spelling) in wanted:
                    record(kind, c.spelling, c)
            elif c.kind == ci.CursorKind.TYPEDEF_DECL:
                u = c.underlying_typedef_type.get_declaration()
                if u.kind in (ci.CursorKind.STRUCT_DECL, ci.CursorKind.UNION_DECL) and u.is_definition() \
                        and ("typedef", c.spelling) in wanted:
                    record("typedef", c.spelling, u, typedef=c)
            elif c.kind == ci.CursorKind.ENUM_DECL and c.spelling in wanted_enums and c.is_definition():
                items = [{"name": e.spelling, "value": e.enum_value, "line": e.location.line - offset}
                         for e in c.get_children() if e.kind == ci.CursorKind.ENUM_CONSTANT_DECL]
                result["enums"][c.spelling] = {"line": c.location.line - offset, "items": items}

    def record(kind, name, decl, typedef=None):
        t = decl.type
        end = decl.extent.end.line
        start = decl.extent.start.line
        bad = [d for d in diags if d[0] == vname and start <= d[1] <= end]
        if bad:
            result["errors_in_targets"].append({"name": name, "diags": [d[3] for d in bad]})
        size = t.get_size()
        if size < 0:
            raise RuntimeError("no size for %s" % name)
        result["structs"][kind + " " + name] = {
            "line": (typedef or decl).location.line - offset, "size": size, "kind": kind,
            "fields": fields_of(t, 0)}

    visit(tu.cursor)
    json.dump(result, sys.stdout)


def run_parse(src, name, path, deps, want, enums, deadline):
    remaining = deadline - time.time()
    if remaining <= 0:
        raise Fail("total time limit of %d s exceeded before parsing %s:%s" % (TOTAL_LIMIT, name, path))
    limit = min(PER_FILE_LIMIT, remaining)
    req = {"name": path, "text": src.read(name, path),
           "deps": [{"name": dp, "text": src.read(dn, dp)} for dn, dp in deps],
           "want": [{"kind": k, "name": n} for k, n in want], "enums": list(enums)}
    try:
        r = subprocess.run([sys.executable, "-I", os.path.abspath(__file__), "--worker"],
                           input=json.dumps(req), capture_output=True, text=True, timeout=limit)
    except subprocess.TimeoutExpired:
        raise Fail("parse of %s:%s exceeded %d s" % (name, path, limit))
    if r.returncode != 0:
        raise Fail("parse of %s:%s failed: %s" % (name, path, (r.stderr or r.stdout).strip()[-500:]))
    res = json.loads(r.stdout)
    if res["errors_in_targets"]:
        raise Fail("compile errors inside target structs of %s:%s: %s" % (name, path, res["errors_in_targets"]))
    return res


# --------------------------------------------------------------------------------------
# Second text pass over a struct body
# --------------------------------------------------------------------------------------
TYPE_SIZES = {"u8": 1, "__u8": 1, "char": 1, "u16": 2, "__u16": 2, "__le16": 2, "__be16": 2,
              "u32": 4, "__u32": 4, "__le32": 4, "__be32": 4, "u64": 8, "__u64": 8, "__le64": 8,
              "__be64": 8,
              # BSD-style names used by e2fsprogs headers before v1.43
              "u_int8_t": 1, "u_int16_t": 2, "u_int32_t": 4, "u_int64_t": 8}


def active_lines(body_text):
    """Apply #ifdef/#if/#else/#endif for the known macro set; drop other directives."""
    known_true = {"__KERNEL__"}
    out = []
    stack = []  # list of (active_now, parent_active, taken)
    active = True
    for ln in body_text.split("\n"):
        s = ln.strip()
        m = re.match(r"#\s*(ifdef|ifndef|if|else|endif)\b\s*(.*)$", s)
        if m:
            d, arg = m.group(1), m.group(2).strip()
            if d in ("ifdef", "ifndef"):
                cond = arg in known_true
                cond = cond if d == "ifdef" else not cond
                stack.append((active, cond))
                active = active and cond
            elif d == "if":
                if re.match(r"__GNUC_PREREQ\b", arg):
                    cond = False
                else:
                    raise Fail("self-check cannot evaluate '#if %s'" % arg)
                stack.append((active, cond))
                active = active and cond
            elif d == "else":
                parent, cond = stack[-1]
                stack[-1] = (parent, not cond)
                active = parent and (not cond)
            else:
                parent, _ = stack.pop()
                active = parent
            continue
        if s.startswith("#"):
            continue
        if active:
            out.append(ln)
    return "\n".join(out)


def struct_body(text, kind, name, typedef):
    clean = strip_comments(text)
    if typedef:
        pat = re.compile(r"typedef\s+struct\s*\{")
        # find the typedef whose closing brace is followed by the name
        for m in pat.finditer(clean):
            j = clean.index("{", m.start())
            depth, k = 0, j
            while True:
                if clean[k] == "{":
                    depth += 1
                elif clean[k] == "}":
                    depth -= 1
                    if depth == 0:
                        break
                k += 1
            tail = re.match(r"\s*(\w+)\s*;", clean[k + 1:])
            if tail and tail.group(1) == name:
                return clean[j + 1:k]
        raise Fail("text pass: typedef %s not found" % name)
    m = re.search(r"\b%s\s+%s\s*\{" % (kind, re.escape(name)), clean)
    if not m and kind == "struct" and re.search(r"typedef\s+struct\s*\{", clean):
        # older headers declare `typedef struct { ... } name;` (posix_acl_xattr_entry before v5.x)
        try:
            return struct_body(text, kind, name, True)
        except Fail:
            pass
    if not m:
        raise Fail("text pass: %s %s not found" % (kind, name))
    j = m.end() - 1
    depth, k = 0, j
    while True:
        if clean[k] == "{":
            depth += 1
        elif clean[k] == "}":
            depth -= 1
            if depth == 0:
                break
        k += 1
    return clean[j + 1:k]


def text_fields(text, kind, name, typedef, defs, known_sizes):
    """Return [(field name, size)] from the struct body text."""
    body = active_lines(struct_body(text, kind, name, typedef))
    if "{" in body:
        raise Fail("text pass: nested braces in %s" % name)
    out = []
    for stmt in body.split(";"):
        stmt = " ".join(stmt.split())
        if not stmt:
            continue
        stmt = re.sub(r"__attribute__\s*\(\(.*?\)\)", "", stmt)
        m = re.match(r"^((?:struct|union)\s+\w+|[A-Za-z_]\w*(?:\s+(?:int|long|char))*)\s+(.*)$", stmt)
        if not m:
            raise Fail("text pass: cannot read field statement %r in %s" % (stmt, name))
        tname, rest = m.group(1), m.group(2)
        if tname.startswith(("struct ", "union ")):
            base = known_sizes.get(tname)
        else:
            base = TYPE_SIZES.get(tname, known_sizes.get(tname))
        if base is None:
            raise Fail("text pass: unknown type %r in %s" % (tname, name))
        for decl in rest.split(","):
            decl = decl.strip()
            dm = re.match(r"^(\w+)\s*((?:\[[^\]]*\]\s*)*)$", decl)
            if not dm:
                raise Fail("text pass: cannot read declarator %r in %s" % (decl, name))
            fname, dims = dm.group(1), dm.group(2)
            size = base
            for dim in re.findall(r"\[([^\]]*)\]", dims):
                dim = dim.strip()
                size *= eval_int(dim, defs) if dim else 0
            out.append((fname, size))
    return out


# --------------------------------------------------------------------------------------
# Row construction
# --------------------------------------------------------------------------------------
class Rows:
    def __init__(self):
        self.rows = []

    def add(self, item, group, value, ref, how, notes=""):
        self.rows.append([tsv_clean(item), tsv_clean(group), tsv_clean(value), ref, how, tsv_clean(notes)])


def hexdec(v):
    return str(v)


# ---------------------------------------------------------------- tags, list file (same block in the six on-disk anchor extractors)
PINNED = {"linux": "v7.3", "e2fsprogs": "v1.47.4"}
LIST_HEADER = ["item", "group", "value", "key", "ref", "how", "notes"]


def tag_key(tag):
    """Sort key of a release tag (v2.6.28, v5.2, v1.47.4): its first four numbers."""
    n = [int(x) for x in re.findall(r"\d+", tag)]
    return tuple((n + [0, 0, 0, 0])[:4])


def find_checkout(root, name, tag):
    """A git checkout of source `name` that has `tag`: the directory of the tag first, then the others (a tag directory
    may be an empty repository); None when no checkout has it."""
    base = os.path.join(root, name)
    cands = [os.path.join(base, tag)] + [os.path.join(base, d) for d in (sorted(os.listdir(base)) if os.path.isdir(base) else [])]
    for g in cands:
        if os.path.exists(os.path.join(g, ".git")) and subprocess.run(
                ["git", "-C", g, "rev-parse", "-q", "--verify", tag + "^{commit}"], capture_output=True).returncode == 0:
            return g
    return None


def tag_exists(root, name, tag):
    return os.path.isdir(os.path.join(root, name, tag)) or find_checkout(root, name, tag) is not None


def tags_from_args(a):
    """Resolve --at-tag (TAG, or NAME=TAG[,NAME=TAG] with NAME linux or e2fsprogs) over --linux-tag/--e2fsprogs-tag.
    A bare TAG applies to every source that has that tag; the other source keeps its own tag. Returns {name: tag}."""
    tags = {"linux": a.linux_tag, "e2fsprogs": a.e2fsprogs_tag}
    for part in (a.at_tag or "").split(","):
        if not part.strip():
            continue
        name, _, tag = part.strip().rpartition("=")
        names = [name] if name else [n for n in PINNED if tag_exists(a.src_root, n, tag)]
        if not names or any(n not in PINNED for n in names) or not all(tag_exists(a.src_root, n, tag) for n in names):
            raise Fail("--at-tag %s: no such source or tag under %s" % (part, a.src_root))
        for n in names:
            tags[n] = tag
    return tags


def absent_row(tag, source, path, group, required_from):
    """The one row for an input that the extractor declares as required only from `required_from` and that is not at `tag`."""
    item, value = "not present at " + tag, "%s:%s" % (source, path)
    # the ref has no file to point at: it is the row's own key with spaces made "_", which the citation check accepts as an anchor key
    return (item, group, value, re.sub(r"\s+", "_", "%s|%s|%s" % (item, group, value)), "absent",
            "input declared as required from %s; not read at %s" % (required_from, tag))


def must_be_absent_ok(tag, required_from, what):
    """True when `what` may be absent at `tag` (before its declared tag); raises Fail when it was required there."""
    if tag_key(tag) < tag_key(required_from):
        return True
    raise Fail("%s is required from %s and is missing at %s" % (what, required_from, tag))


def write_list(path, rows, tags):
    """Write the list: header item group value key ref how notes. `rows` are (item, group, value, ref, how, notes).
    A ref into a source at a tag other than the pinned one gets @tag. Rows with one key from one source are merged (the first
    ref stays, the others go to notes); one key from two sources is a failure (the extractor must give them different groups).
    The file is read back and checked (header, 7 cells, key = item|group|value, keys unique). Returns the row count."""
    def clean(s):
        return re.sub(r"[\t\r\n]+", " ", str(s))
    out, by_key = [], {}
    for item, group, value, ref, how, notes in rows:
        item, group, value, ref, how, notes = (clean(x) for x in (item, group, value, ref, how, notes))
        m = re.match(r"^(linux|e2fsprogs):", ref)
        if m and "@" not in ref and tags[m.group(1)] != PINNED[m.group(1)]:
            ref += "@" + tags[m.group(1)]
        key = "%s|%s|%s" % (item, group, value)
        if key in by_key:
            first = by_key[key]
            if first[4].split(":")[0] != ref.split(":")[0]:
                raise Fail("duplicate key %r from two sources (%s, %s)" % (key, first[4], ref))
            first[6] = (first[6] + "; " if first[6] else "") + "also " + ref
            continue
        by_key[key] = [item, group, value, key, ref, how, notes]
        out.append(by_key[key])
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\t".join(LIST_HEADER) + "\n")
        for r in out:
            f.write("\t".join(r) + "\n")
    with open(path, encoding="utf-8", newline="") as f:
        lines = f.read().split("\n")
    seen = set()
    if lines[0].split("\t") != LIST_HEADER or lines[-1] != "" or len(lines) - 2 != len(out):
        raise Fail("%s: read-back differs from what was written" % path)
    for n, line in enumerate(lines[1:-1], 2):
        c = line.split("\t")
        if len(c) != 7 or c[3] != "|".join(c[:3]) or c[3] in seen:
            raise Fail("%s:%d: bad row or duplicate key after write: %r" % (path, n, line))
        seen.add(c[3])
    return len(out)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--src-root", default=os.environ.get("CORPUS_SRC") or os.path.expanduser("~/.cache/corpus-src"))
    ap.add_argument("--linux-tag", default=PINNED["linux"])
    ap.add_argument("--e2fsprogs-tag", default=PINNED["e2fsprogs"])
    ap.add_argument("--at-tag", help="TAG, or NAME=TAG[,NAME=TAG] (NAME linux or e2fsprogs): run at that release")
    ap.add_argument("--out", default=".corpus-work/ext4/lists/on-disk/struct-fields-shared.tsv")
    ap.add_argument("--worker", action="store_true", help=argparse.SUPPRESS)
    args = ap.parse_args()
    if not args.worker and not args.out:
        ap.error("--out is required")
    if args.worker:
        worker_main()
        return 0
    try:
        return run(args)
    except Fail as e:
        print("FAIL: %s" % e, file=sys.stderr)
        return 2


def run(args):
    t0 = time.time()
    deadline = t0 + TOTAL_LIMIT
    tags = tags_from_args(args)
    args.linux_tag, args.e2fsprogs_tag = tags[L], tags[E]
    src = Sources(args.src_root, {L: args.linux_tag, E: args.e2fsprogs_tag})
    rows = Rows()
    absent = {}     # key -> row: one "not present at <tag>" row per input

    def not_present(sname, thing, path, group):
        """`thing` (a file, name or group of REQUIRED_FROM) is missing: allowed before its release, else Fail."""
        if (sname, thing) not in REQUIRED_FROM:
            raise Fail("%s:%s is missing at %s and is not declared in REQUIRED_FROM" % (sname, thing, src.tags[sname]))
        must_be_absent_ok(src.tags[sname], REQUIRED_FROM[(sname, thing)], "%s:%s" % (sname, thing))
        if sname == E and not group.startswith("e2fsprogs:"):
            group = "e2fsprogs:" + group
        r = absent_row(src.tags[sname], sname, path, group, REQUIRED_FROM[(sname, thing)])
        absent.setdefault(r[3], r)
    checks = []  # (description, ok)
    problems = []
    skipped_files = set()
    orig_of = {}    # (source, resolved path) -> the path of the table entry

    def check(desc, ok):
        checks.append((desc, ok))
        if not ok:
            problems.append(desc)

    def skip(msg):
        print("SKIP: %s" % msg, file=sys.stderr)

    def resolve(sname, path, quiet=False):
        """The file of a table entry that exists at the tag: the path itself, else a known older location.
        A late file that exists nowhere gives None (a SKIP line once); any other missing file fails."""
        for p in [path] + ALT_PATHS.get((sname, path), []):
            if src.exists(sname, p):
                orig_of[(sname, p)] = path
                return p
        if quiet:
            return None
        if (sname, path) in LATE_FILES:
            if (sname, path) not in skipped_files:
                skipped_files.add((sname, path))
                not_present(sname, path, path, path)
                skip("%s:%s is not present at %s (required from %s): its structs and constants are not read"
                     % (sname, path, src.tags[sname], REQUIRED_FROM[(sname, path)]))
            return None
        raise Fail("expected file missing: %s:%s at %s" % (sname, path, src.tags[sname]))

    # ---- table entries resolved to the files of this tag ------------------------------------
    old_items = set()   # (sname, resolved path, kind, name): older-form entries, optional
    structs = []
    for sname, path, kind, name, group in STRUCTS:
        p = resolve(sname, path)
        if p:
            structs.append((sname, p, kind, name, group))
    for sname, path, kind, name, group in OLD_STRUCTS:
        p = resolve(sname, path, quiet=True)
        if p and (sname, p, kind, name, group) not in structs:
            structs.append((sname, p, kind, name, group))
            old_items.add((sname, p, kind, name))
    enums_t = []
    for sname, path, ename, group in ENUMS:
        p = resolve(sname, path)
        if p:
            enums_t.append((sname, p, ename, group))
    resolved_deps = {}
    for key, deps in DEPS.items():
        rk = resolve(key[0], key[1], quiet=True)
        if rk:
            resolved_deps[(key[0], rk)] = [(dn, dp2) for dn, dp in deps
                                           for dp2 in [resolve(dn, dp, quiet=True)] if dp2]
    fs_priv = (L, "fs/crypto/fscrypt_private.h")
    if fs_priv in LATE_FILES and src.exists(*fs_priv) and not resolved_deps.get(fs_priv):
        # before include/uapi/linux/fscrypt.h (v5.4) the FS_* sizes of fscrypt_context are in uapi fs.h
        resolved_deps[fs_priv] = [(L, "include/uapi/linux/fs.h")]

    # ---- structs and enums (libclang) -----------------------------------------------
    by_file = {}
    for sname, path, kind, name, group in structs:
        by_file.setdefault((sname, path), []).append((kind, name, group))
    enum_by_file = {}
    for sname, path, ename, group in enums_t:
        enum_by_file.setdefault((sname, path), []).append((ename, group))
    parsed = {}
    for key in sorted(set(by_file) | set(enum_by_file)):
        sname, path = key
        deps = resolved_deps.get(key, [])
        want = [(k, n) for k, n, _ in by_file.get(key, [])]
        enums = [e for e, _ in enum_by_file.get(key, [])]
        res = run_parse(src, sname, path, deps, want, enums, deadline)
        parsed[key] = res

    sizes_by_source = {L: {}, E: {}}
    for key, items in sorted(by_file.items()):
        sname, path = key
        res = parsed[key]
        text = src.read(sname, path)
        defs = {}
        for dn, dp in [key] + list(resolved_deps.get(key, [])):
            defs.update(defs_of(src.read(dn, dp)))
        for kind, name, group in items:
            s = res["structs"].get("%s %s" % (kind, name))
            if s is None:
                if (sname, path, kind, name) in old_items:
                    continue    # older form that this tag does not have
                if (sname, name) in REQUIRED_FROM:
                    not_present(sname, name, "%s#%s %s" % (path, kind, name), group)
                    continue
                raise Fail("struct not found by the parser: %s %s in %s:%s" % (kind, name, sname, path))
            typedef = kind == "typedef"
            ckind = "struct" if typedef else kind
            ref0 = "%s:%s:%d" % (sname, path, s["line"])
            sizes_by_source[sname][name] = s["size"]
            label = ("typedef " if typedef else kind + " ") + name
            pack = ""
            rows.add(label, group, s["size"], ref0, "parsed",
                     "sizeof in bytes; %d fields%s" % (len(s["fields"]), pack))
            if ckind == "union":
                rows.rows[-1][5] += "; union: members share offset 0"
            # second pass: field names and sizes by text
            known = {"struct " + n: sz for n, sz in sizes_by_source[sname].items()}
            known.update(sizes_by_source[sname])
            tf = text_fields(text, ckind, name, typedef, defs, known)
            pf = [(f["name"], f["size"]) for f in s["fields"]]
            if ckind == "union":
                names_ok = [n for n, _ in tf] == [n for n, _ in pf]
                size_ok = max(sz for _, sz in tf) == s["size"]
            else:
                names_ok = [n for n, _ in tf] == [n for n, _ in pf]
                size_ok = sum(sz for _, sz in tf) == s["size"]
            check("%s:%s field names match text pass (%d fields)" % (sname, name, len(pf)), names_ok)
            check("%s:%s field sizes %s sizeof %d" % (sname, name, "sum to" if ckind != "union" else "max to",
                                                       s["size"]), size_ok and [x for _, x in tf] == [x for _, x in pf])
            for f in s["fields"]:
                if f["size"] < 0:
                    raise Fail("%s.%s has no size" % (name, f["name"]))
                note = "type %s" % f["type"]
                if f["type"].endswith("[]"):
                    note += "; flexible array member: offset fixed, length variable (size 0 here)"
                rows.add("%s.%s" % (name, f["name"]), group, "%d:%d" % (f["offset"], f["size"]),
                         "%s:%s:%d" % (sname, path, f["line"]), "parsed", note + "; value is offset:size in bytes")

    # enums
    for key, items in sorted(enum_by_file.items()):
        sname, path = key
        text = src.read(sname, path)
        for ename, group in items:
            en = parsed[key]["enums"].get(ename)
            if en is None:
                if (sname, ename) in REQUIRED_FROM:
                    not_present(sname, ename, "%s#enum %s" % (path, ename), group)
                    continue
                raise Fail("enum not found by the parser: %s in %s:%s" % (ename, sname, path))
            body = strip_comments(text)
            m = re.search(r"enum\s+%s\s*\{(.*?)\}" % re.escape(ename), body, re.S)
            if not m:
                raise Fail("text pass: enum %s not found" % ename)
            tnames = [x.split("=")[0].strip() for x in m.group(1).split(",") if x.strip()]
            check("%s:enum %s names match text pass (%d)" % (sname, ename, len(tnames)),
                  tnames == [i["name"] for i in en["items"]])
            for i in en["items"]:
                rows.add(i["name"], group, i["value"], "%s:%s:%d" % (sname, path, i["line"]), "parsed",
                         "enumerator of enum %s" % ename)

    # ---- constants (text) ---------------------------------------------------------------
    defs_by_file = {}
    taken = {}  # (source, path) -> set of selected names
    define_entries = [(s_, p_, rx_, g_, False) for s_, p_, rx_, g_ in DEFINES]
    define_entries += [(s_, p_, rx_, g_, True) for s_, p_, rx_, g_ in OLD_DEFINES]
    for sname, opath, rx, group, old in define_entries:
        path = resolve(sname, opath, quiet=old)
        if path is None:
            continue
        text = src.read(sname, path)
        prefix = "%s:%s" % (sname, path)
        defs = defs_by_file.setdefault((sname, path), defs_of(text))
        pat = re.compile(r"(?:%s)$" % rx)
        found = [(ln, nm, pr, bd) for ln, nm, pr, bd in logical_defines(text) if pat.match(nm)]
        # independent count over the raw text
        raw = re.findall(r"^[ \t]*#[ \t]*define[ \t]+((?:%s))(?![\w])" % rx, text, re.M)
        if not found and not raw and (old or (sname, group) in REQUIRED_FROM):
            if not old:
                not_present(sname, group, "%s#/%s/" % (path, rx), group)
            continue
        check("%s defines for /%s/: %d rows, %d raw matches" % (prefix, rx, len(found), len(raw)),
              len(found) == len(raw) and len(found) > 0)
        for ln, nm, pr, bd in found:
            val = bd
            note = "#define"
            if pr:
                note = "function-like macro %s%s" % (nm, pr)
            else:
                try:
                    n = eval_int(bd, defs_by_file[(sname, path)])
                    if not re.fullmatch(r"\(?\s*(0[xX][0-9a-fA-F]+|\d+)[uUlL]*\s*\)?", bd):
                        note = "evaluates to %d (0x%x)" % (n, n & 0xFFFFFFFF)
                        if nm == "UTF8_LATEST":
                            sh = eval_int("UNICODE_MAJ_SHIFT", defs), eval_int("UNICODE_MIN_SHIFT", defs)
                            note += "; Unicode %d.%d.%d" % ((n >> sh[0]) & 255, (n >> sh[1]) & 255, n & 255)
                except Fail:
                    pass
            rows.add(nm, group, val, "%s:%d" % (prefix, ln), "text-only", note)
        taken.setdefault((sname, path), set()).update(nm for _, nm, _, _ in found)
    for key, names in sorted(REQUIRED_DEFINES.items()):
        kp = resolve(key[0], key[1], quiet=True)
        for n in names:
            have = kp is not None and n in taken.get((key[0], kp), set())
            if not have and (kp is None or (key[0], n) in REQUIRED_FROM):
                if kp is not None:
                    not_present(key[0], n, "%s#%s" % (kp, n), n)
                continue
            check("required constant %s:%s %s extracted" % (key[0], key[1], n), have)

    # macro lists with /* TYPE */ comments
    for sname, opath, macro, group in MACRO_LISTS:
        path = resolve(sname, opath, quiet=True)
        if path is None:
            if (sname, opath) not in LATE_FILES:
                resolve(sname, opath)   # raises: required file missing
            continue
        text = src.read(sname, path)
        lines = text.split("\n")
        start = next((i for i, l in enumerate(lines) if re.match(r"^\s*#\s*define\s+%s\b" % macro, l)), None)
        if start is None:
            if (sname, macro) in REQUIRED_FROM:
                not_present(sname, macro, "%s#%s" % (path, macro), group)
                continue
            raise Fail("macro %s not found in %s:%s" % (macro, sname, path))
        i = start
        items = []
        while True:
            m = re.search(r"(0[xX][0-9a-fA-F]+|\b\d+\b)\s*,?\s*/\*\s*(\w+)\s*\*/", lines[i]) if i > start else None
            if m:
                items.append((i + 1, m.group(2), m.group(1)))
            if not lines[i].rstrip().endswith("\\"):
                break
            i += 1
        # the entries are the quota types in order (USR, GRP, then PRJ where the release has project quota in
        # this format); the count is compared with the `/* ...QUOTA */` type comments of the macro text
        body = "\n".join(lines[start:i + 1])
        n_text = len(re.findall(r"/\*\s*(?:USR|GRP|PRJ)QUOTA\s*\*/", body))
        check("%s:%s %s has %d entries, the types USRQUOTA, GRPQUOTA, PRJQUOTA in order (%d type comments in the text)"
              % (sname, path, macro, len(items), n_text),
              2 <= len(items) <= 3 and len(items) == n_text
              and [x[1] for x in items] == ["USRQUOTA", "GRPQUOTA", "PRJQUOTA"][:len(items)])
        for ln, qt, val in items:
            rows.add("%s[%s]" % (macro, qt), group, val, "%s:%s:%d" % (sname, path, ln), "text-only",
                     "entry of %s" % macro)

    # utf8agetab
    sname, opath, tab, group = AGETAB
    path = resolve(sname, opath)
    uni_defs = {}
    for up in ("include/linux/unicode.h", "fs/unicode/utf8n.h"):
        if src.exists(L, up):
            for k, v in defs_of(src.read(L, up)).items():
                uni_defs.setdefault(k, v)
    if path is not None:
        text = src.read(sname, path)
        m = re.search(r"static const unsigned int %s\[\]\s*=\s*\{(.*?)\};" % tab, text, re.S)
        if not m:
            raise Fail("table %s not found in %s:%s" % (tab, sname, path))
        body_start = text[:m.start(1)].count("\n") + 1
        ents = []
        for off, ln in enumerate(m.group(1).split("\n")):
            s = ln.strip().rstrip(",").strip()
            if s:
                ents.append((body_start + off, s))
        sh_maj = eval_int("UNICODE_MAJ_SHIFT", uni_defs)
        sh_min = eval_int("UNICODE_MIN_SHIFT", uni_defs)
        vals = []
        for idx, (ln, s) in enumerate(ents):
            v = int(s, 0)
            vals.append(v)
            if v == 0:
                note = "terminator of the version list"
            else:
                note = "Unicode %d.%d.%d" % ((v >> sh_maj) & 255, (v >> sh_min) & 255, v & 255)
            rows.add("%s[%d]" % (tab, idx), group, "0x%x" % v, "%s:%s:%d" % (sname, path, ln), "text-only", note)
        if "UTF8_LATEST" in uni_defs:
            latest, latest_name = eval_int("UTF8_LATEST", uni_defs), "UTF8_LATEST"
        else:
            # v5.x: the latest version is the `utf8vers` constant of the data file itself
            mv = re.search(r"static const unsigned int utf8vers\s*=\s*(0[xX][0-9a-fA-F]+)\s*;", text)
            latest, latest_name = (int(mv.group(1), 0), "utf8vers") if mv else (None, None)
        check("utf8agetab: %d entries; count by regex %d" % (len(vals), len(re.findall(r"0x[0-9a-fA-F]+|(?<![\w])0(?![\w])", m.group(1)))),
              len(vals) == len(re.findall(r"0x[0-9a-fA-F]+|(?<![\w])0(?![\w])", m.group(1))))
        if latest is None:
            skip("neither UTF8_LATEST nor utf8vers found at %s: the latest-version check is not run" % src.tags[L])
        else:
            check("utf8agetab: largest entry equals %s (0x%x)" % (latest_name, latest), max(vals) == latest)
        check("utf8agetab: entries ascend", vals == sorted(vals))

    # e2fsprogs encoding map
    sname, opath, tab, group = ENCMAP
    path = resolve(sname, opath)
    if path is not None:
        text = src.read(sname, path)
        clean = strip_comments(text)
        m = re.search(r"%s\[\]\s*=\s*\{(.*?)\n\};" % tab, clean, re.S)
        if not m:
            raise Fail("table %s not found in %s:%s" % (tab, sname, path))
        e_defs = defs_by_file[(E, "lib/ext2fs/ext2_fs.h")]
        ents = re.findall(r"\{\s*(?:\.\w+\s*=\s*[^,]+,\s*)+\}", m.group(1), re.S)
        ncount = len(re.findall(r"\.name\s*=", m.group(1)))
        check("%s:%s %s entries: %d; .name count %d" % (sname, path, tab, len(ents), ncount),
              len(ents) == ncount and ncount > 0)
        for ent in ents:
            nm = re.search(r'\.name\s*=\s*"([^"]*)"', ent).group(1)
            mg = re.search(r"\.encoding_magic\s*=\s*(\w+)", ent).group(1)
            df = re.search(r"\.default_flags\s*=\s*(\w+)", ent).group(1)
            pos = clean.index(ent)
            ln = clean[:pos].count("\n") + 1
            rows.add(nm, group, eval_int(mg, e_defs), "%s:%s:%d" % (sname, path, ln), "text-only",
                     "encoding_magic %s; default_flags %s" % (mg, df))

    # ---- cross checks ---------------------------------------------------------------------
    # quota: sizes the source states
    qt = sizes_by_source[L]
    qe = sizes_by_source[E]
    qpath = resolve(*QUOTA_SIZE_STATEMENT, quiet=True)
    lq_path = resolve(L, "fs/quota/quotaio_v2.h", quiet=True)
    if qpath is not None and lq_path is not None and "qt_disk_dqdbheader" in qt and "v2r0_disk_dqblk" in qt:
        qtext = src.read(L, qpath)
        m16 = re.search(r"padded to (\d+) bytes", qtext)
        m21 = re.search(r"exactly (\d+) quota-entries in a block", qtext)
        check("quota_tree.h states 'padded to 16 bytes' and 'exactly 21 quota-entries'", bool(m16 and m21))
        if m16 and m21:
            check("qt_disk_dqdbheader sizeof %d equals the %s bytes the source states" % (qt["qt_disk_dqdbheader"], m16.group(1)),
                  qt["qt_disk_dqdbheader"] == int(m16.group(1)))
            lq = defs_by_file[(L, lq_path)]
            blk = 1 << eval_int("V2_DQBLKSIZE_BITS", lq)
            check("(block %d - header) / sizeof(v2r0_disk_dqblk) = %s entries, the source states %s"
                  % (blk, (blk - qt["qt_disk_dqdbheader"]) // qt["v2r0_disk_dqblk"], m21.group(1)),
                  (blk - qt["qt_disk_dqdbheader"]) // qt["v2r0_disk_dqblk"] == int(m21.group(1)))
    else:
        skip("quota_tree.h size statements not checked: no fs/quota/quota_tree.h or no quota structs at %s" % args.linux_tag)
    # e2fsprogs states 1 << QT_BLKSIZE_BITS
    for n in ("v2_disk_dqheader", "v2_disk_dqinfo", "v2r0_disk_dqblk", "v2r1_disk_dqblk", "qt_disk_dqdbheader",
              "posix_acl_xattr_entry"):
        if n in qt and n in qe:
            check("sizeof %s equal in linux (%d) and e2fsprogs (%d)" % (n, qt[n], qe[n]), qt[n] == qe[n])
    # e2fsprogs QT_BLKSIZE equals the kernel leaf block size
    eq_path = resolve(E, "lib/support/quotaio_tree.h", quiet=True)
    lq_path = resolve(L, "fs/quota/quotaio_v2.h", quiet=True)
    if eq_path is not None and lq_path is not None and (L, lq_path) in defs_by_file and (E, eq_path) in defs_by_file:
        check("QT_BLKSIZE (e2fsprogs) equals 1 << V2_DQBLKSIZE_BITS (linux)",
              eval_int("QT_BLKSIZE", defs_by_file[(E, eq_path)]) == 1 << eval_int("V2_DQBLKSIZE_BITS", defs_by_file[(L, lq_path)]))
    # fscrypt context sizes: nonce + key id etc. are what the version byte layout implies
    if "fscrypt_context_v1" in qt:
        check("fscrypt_context_v1 sizeof %d = 4 + KEY_DESCRIPTOR_SIZE + FILE_NONCE_SIZE" % qt["fscrypt_context_v1"],
              qt["fscrypt_context_v1"] == 4 + 8 + 16)
    if "fscrypt_context_v2" in qt:
        check("fscrypt_context_v2 sizeof %d = 8 + KEY_IDENTIFIER_SIZE + FILE_NONCE_SIZE" % qt["fscrypt_context_v2"],
              qt["fscrypt_context_v2"] == 8 + 16 + 16)
    if "fsverity_descriptor" in qt:
        check("fsverity_descriptor sizeof %d is the 256 bytes the format fixes" % qt["fsverity_descriptor"],
              qt["fsverity_descriptor"] == 256)

    # per-file #define totals (independent raw count) are reported, not compared
    totals = []
    for (sname, path), names in sorted(taken.items()):
        raw_total = len(re.findall(r"^[ \t]*#[ \t]*define[ \t]+\w+", src.read(sname, path), re.M))
        totals.append((sname, path, len(names), raw_total))

    # ---- output ---------------------------------------------------------------------------
    rows.rows.sort(key=lambda r: (r[1], r[0], r[3]))
    seen = set()
    for r in rows.rows:
        k = (r[0], r[1], r[3])
        if k in seen:
            raise Fail("duplicate row %r" % (k,))
        seen.add(k)
    print("self-check:")
    for desc, ok in checks:
        print("  %s %s" % ("ok  " if ok else "FAIL", desc))
    print("constants selected / total #define lines per file:")
    for sname, path, sel, tot in totals:
        print("  %s:%s %d / %d" % (sname, path, sel, tot))
    if problems:
        raise Fail("%d self-check mismatches" % len(problems))
    out_rows = [tuple(r) for r in rows.rows] + list(absent.values())
    n_written = write_list(args.out, out_rows, tags)
    print("wrote %d rows (%d parsed or read, %d not-present, %d merged as same-key duplicates)"
          % (n_written, len(rows.rows), len(absent), len(out_rows) - n_written))
    by_group = {}
    by_how = {}
    for r in rows.rows:
        by_group[r[1]] = by_group.get(r[1], 0) + 1
        by_how[r[4]] = by_how.get(r[4], 0) + 1
    print("rows: %d" % len(rows.rows))
    print("by how: %s" % ", ".join("%s=%d" % kv for kv in sorted(by_how.items())))
    print("by group:")
    for g, n in sorted(by_group.items()):
        print("  %s\t%d" % (g, n))
    return 0


if __name__ == "__main__":
    sys.exit(main())
