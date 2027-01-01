#!/usr/bin/env python3
"""Write locators.tsv for SquashFS (record-format section 5), one row per on-disk struct of struct-fields.tsv.

Usage (from the repository root):
    python make_locators.py [--src SRC_ROOT] [--root REPO_ROOT] [--out locators.tsv]
SRC_ROOT defaults to ${CORPUS_SRC:-~/.cache/corpus-src}; REPO_ROOT to the current directory. Reads
<REPO_ROOT>/.corpus-work/squashfs/lists/on-disk/struct-fields.tsv. Columns `structure size locator kind pointer`.
Every source's spelling of a struct gets its own row (same locator). Exits non-zero if a struct has no locator, or if a
pointer line no longer names its function in the kernel source at linux v7.3.
Groups named `encoding` are encodings (block-size words, metadata header), not structs: they get no row, except one
extra row `metadata block header` (2 bytes before each metadata block).
Kinds: fixed, table-start, table-entry, inode-ref, dir-listing, data-block, xattr-ref (closed list; none added).
"""
import argparse
import os
import re
import sys
from pathlib import Path

K = "linux:fs/squashfs/"
P_SB = K + "super.c:221 squashfs_fill_super"
P_OPT = K + "decompressor.c:110 get_comp_opts"
P_INO = K + "inode.c:122 squashfs_read_inode"
P_DH = K + "dir.c:155 squashfs_readdir"
P_DE = K + "dir.c:171 squashfs_readdir"
P_DI = K + "dir.c:61 get_dir_index_using_offset"
P_FR = K + "fragment.c:50 squashfs_frag_lookup"
P_XT = K + "xattr_id.c:68 squashfs_read_xattr_id_table"
P_XI = K + "xattr_id.c:43 squashfs_xattr_lookup"
P_XE = K + "xattr.c:50 squashfs_listxattr"
P_XV = K + "xattr.c:88 squashfs_listxattr"
P_MH = K + "cache.c:199 squashfs_cache_get"

# (regex on the bare struct name, locator, kind, pointer); first match wins.
RULES = [
    (r"^(squashfs_super_block|sqfs_super_t)$",
     "the superblock: bytes 0..95 of the image (SQUASHFS_START = 0)", "fixed", P_SB),
    (r"^(disk_comp_opts|comp_opts|lz4_comp_opts|gzip_comp_opts|lzo_comp_opts|zstd_comp_opts|gzip_options_t|lz4_options|xz_options_t|zstd_options_t)$",
     "the compression options: payload of the metadata block at byte 96 (stream position 0 of that one-block stream), present only when the COMP_OPT flag (0x400) of `flags` is set",
     "fixed", P_OPT),
    (r"^(squashfs_(base|dir|ldir|reg|lreg|symlink|dev|ldev|ipc|lipc)_inode(_header)?|sqfs_inode_t|sqfs_inode_(dir|dir_ext|file|file_ext|slink|slink_ext|dev|dev_ext|ipc|ipc_ext)_t)$",
     "the inode of path P: inode reference (metadata block start relative to inode_table_start, offset) from its directory entry or `root_inode`; offset is into the inode metadata stream",
     "inode-ref", P_INO),
    (r"^(squashfs_dir_header|sqfs_dir_header_t)$",
     "the i-th header of the directory listing of directory P: `start_block` (relative to directory_table_start) and `offset` of its inode, into the directory metadata stream; listing length is inode `file_size` - 3",
     "dir-listing", P_DH),
    (r"^(squashfs_dir_entry|sqfs_dir_entry_t)$",
     "the j-th entry after the i-th header of the directory listing of directory P (same stream position rule as the header; entries follow their header)",
     "dir-listing", P_DE),
    (r"^(squashfs_dir_index|sqfs_dir_index_t)$",
     "the i-th index entry that follows the fixed part of the extended directory inode (ldir) of directory P: in the inode metadata stream, inode reference of P, then the fixed part, then the entries; its `start_block` is relative to directory_table_start",
     "inode-ref", P_DI),
    (r"^(squashfs_fragment_entry|sqfs_fragment_entry_t)$",
     "fragment entry n: word n // 512 of the index at fragment_table_start (8-byte metadata block start), then offset (n % 512) * 16 in that metadata block's stream; its `start_block` locates the fragment data block",
     "table-entry", P_FR),
    (r"^(squashfs_xattr_id_table|squashfs_xattr_table|sqfs_xattr_id_table_t)$",
     "the xattr id table header at byte offset xattr_id_table_start; followed by the index of 8-byte metadata block pointers (ceil(xattr_ids/512) of them)",
     "table-start", P_XT),
    (r"^(squashfs_xattr_id|sqfs_xattr_id_t)$",
     "xattr id entry n (n = xattr id of an inode): index word n // 512, then offset (n % 512) * 16 in that metadata block's stream; its `xattr` is the reference of the entries",
     "table-entry", P_XI),
    (r"^(squashfs_xattr_entry|sqfs_xattr_entry_t)$",
     "the i-th xattr entry of path P: xattr id of its inode -> xattr id entry -> `xattr` reference (block relative to `xattr_table_start` of the id table header, offset) into the xattr metadata stream; `count` entries run back to back, each followed by its value",
     "xattr-ref", P_XE),
    (r"^(squashfs_xattr_val|sqfs_xattr_value_t)$",
     "the value of the i-th xattr entry of path P: directly after its entry's name in the xattr metadata stream; an out-of-line value (type flag 0x100) holds an 8-byte reference (block relative to xattr_table_start, offset) to the real value",
     "xattr-ref", P_XV),
]
EXTRA = [("metadata block header", "2",
          "the 2-byte header before each metadata block of a stream (bit 15 set = stored uncompressed, low 15 bits = stored size); block k of the inode, directory, fragment, id, export or xattr stream starts at the table's start plus the stored sizes of blocks 0..k-1",
          "table-start", P_MH)]
LINES = {  # (file, line, function) checks against the kernel source
    "super.c": [(221, "squashfs_read_table")], "decompressor.c": [(110, "squashfs_read_data")],
    "inode.c": [(122, "squashfs_read_metadata")], "dir.c": [(155, "squashfs_read_metadata"), (171, "squashfs_read_metadata"),
                                                             (61, "squashfs_read_metadata")],
    "fragment.c": [(50, "squashfs_read_metadata")], "xattr_id.c": [(68, "squashfs_read_table"), (43, "squashfs_read_metadata")],
    "xattr.c": [(50, "squashfs_read_metadata"), (88, "squashfs_read_metadata")], "cache.c": [(199, "squashfs_read_data")],
}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--src", default=os.environ.get("CORPUS_SRC") or str(Path.home() / ".cache" / "corpus-src"))
    ap.add_argument("--root", default=".")
    ap.add_argument("--out", default="locators.tsv")
    a = ap.parse_args()
    kdir = Path(a.src) / "linux" / "v7.3" / "fs" / "squashfs"
    for fn, checks in LINES.items():
        p = kdir / fn
        if not p.is_file():
            sys.exit(f"make_locators: missing kernel source {p}")
        text = p.read_text(encoding="utf-8", errors="replace").splitlines()
        for ln, word in checks:
            if word not in text[ln - 1]:
                sys.exit(f"make_locators: {fn}:{ln} does not mention {word}")
    sf = Path(a.root) / ".corpus-work/squashfs/lists/on-disk/struct-fields.tsv"
    if not sf.is_file():
        sys.exit(f"make_locators: missing {sf}")
    structs = {}  # (group) -> {"size": int|None, "variable": bool}
    with open(sf, encoding="utf-8") as f:
        head = f.readline().rstrip("\n").split("\t")
        for ln in f:
            c = dict(zip(head, ln.rstrip("\n").split("\t")))
            g = c["group"]
            s = structs.setdefault(g, {"size": None, "variable": False})
            m = re.fullmatch(r"size=(\d+)", c["value"])
            if c["item"].endswith(".sizeof") and m:
                s["size"] = int(m.group(1))
            if re.fullmatch(r"offset=\d+ size=0 .*", c["value"]):
                s["variable"] = True
    if not structs:
        sys.exit("make_locators: no structs read")
    out, bad = [], []
    for g in sorted(structs):
        src, name = g.split(":", 1)
        if name == "encoding":
            continue
        for rx, loc, kind, ptr in RULES:
            if re.match(rx, name):
                s = structs[g]
                size = "" if s["variable"] or s["size"] is None else str(s["size"])
                out.append((f"{name} ({src})", size, loc, kind, ptr))
                break
        else:
            bad.append(g)
    if bad:
        sys.exit("make_locators: no locator for: " + " ".join(bad))
    out.extend(EXTRA)
    with open(a.out, "w", encoding="utf-8", newline="\n") as f:
        f.write("structure\tsize\tlocator\tkind\tpointer\n")
        for r in out:
            f.write("\t".join(r) + "\n")
    print(f"locators={len(out)} structs={len([g for g in structs if not g.endswith(':encoding')])}")


if __name__ == "__main__":
    sys.exit(main())
