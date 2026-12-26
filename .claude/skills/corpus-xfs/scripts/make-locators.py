#!/usr/bin/env python3
"""Write catalog/xfs/locators.tsv (record-format section 5).

Usage: python make-locators.py [--structs .corpus-work/xfs/anchors/struct-fields/struct-fields.tsv] [--out catalog/xfs/locators.tsv]
Needs: struct-fields.tsv (columns item group value key ref how notes; `group` is the struct name). Exits non-zero when a struct of
the list is neither mapped nor excluded (so a new struct is never dropped silently) or a mapped name is not in the list.

Columns `structure size locator kind pointer`; kind `fixed` (a place the geometry gives) or `field` (found through a field or a
path). `size` is empty (edit offsets are relative to the structure; sizes vary with sector, block and inode size). Formulas follow
preflight/facts/answers.md section 4. Pointer: the struct's first row in struct-fields.tsv, else the extra row's own pointer.
Self-check: the rows written equal mapped structs + extra rows, and every structure name is unique.
"""
import argparse
import csv
import sys
from pathlib import Path

AGH = "k * sb_agblocks * sb_blocksize"
L = {
    "sb": ("fixed", f"the superblock sector of AG k: sector 0 at byte {AGH} (AG 0 is the primary); the backup superblock of AG k (k >= 1) at the same offset; sb_sectsize bytes"),
    "agf": ("fixed", f"the AGF of AG k: sector 1 of the AG header, byte {AGH} + sb_sectsize"),
    "agi": ("fixed", f"the AGI of AG k: sector 2 of the AG header, byte {AGH} + 2 * sb_sectsize"),
    "agfl": ("fixed", f"the AGFL of AG k: sector 3 of the AG header, byte {AGH} + 3 * sb_sectsize"),
    "rtsb": ("fixed", "the realtime superblock: block 0 of the realtime device (with realtime groups, block 0 of realtime group 0; a copy at block 0 of each group)"),
    "inode": ("field", "inode N: agno = N >> (sb_agblklog + sb_inopblog), agbno = (N >> sb_inopblog) & ((1 << sb_agblklog) - 1), slot = N & ((1 << sb_inopblog) - 1); byte (agno * sb_agblocks + agbno) * sb_blocksize + slot * sb_inodesize; special inodes sb_rootino, sb_rbmino, sb_rsumino, sb_uquotino, sb_gquotino, sb_pquotino, sb_metadirino"),
    "fork-root": ("field", "the root of a btree-format fork inside inode N: after the inode core (100 bytes v1/v2, 176 bytes v3) for the data fork, di_forkoff * 8 bytes into the literal area for the attr fork"),
    "extent": ("field", "extent record n of inode N: 16 bytes at n * 16 in the data fork (or attr fork) of inode N, or in a bmbt leaf block"),
    "bmbt": ("field", "a block of the bmap btree of inode N: the root in the fork of the inode, a deeper block the block named by a pointer of its parent (bb_leftsib, bb_rightsib or the ptr array)"),
    "ag-btree": ("field", "a block of a btree of AG k: the root named by agf_roots[] (bnobt, cntbt), agi_root (inobt), agi_free_root (finobt), agf_rmap_root (rmapbt) or agf_refcount_root (refcountbt) of the AGF or AGI of AG k, a deeper block the block named by a pointer of its parent"),
    "dir": ("field", "an entry or block of the directory of path P: walk from sb_rootino; shortform in the data fork of the inode, else the block mapping file offset <n> of the directory inode (data at 0, leaf at 32 GiB, free at 64 GiB)"),
    "dir-sf": ("field", "the shortform directory in the data fork of the directory inode of path P (after the inode core)"),
    "attr": ("field", "attribute entry N of inode I: shortform in the attr fork (di_forkoff * 8 into the literal area), else the block mapping attr-fork file offset <n> of inode I"),
    "attr-sf": ("field", "the shortform attribute list in the attr fork of inode I (di_forkoff * 8 into the literal area)"),
    "symlink": ("field", "the symlink target: local in the data fork of inode N, else in the block mapping file offset 0 of inode N (header xfs_dsymlink_hdr per block on v5)"),
    "dquot": ("field", "the dquot of id X: block X / dquots-per-block of the quota inode (sb_uquotino, sb_gquotino or sb_pquotino), slot X % dquots-per-block"),
    "acl": ("field", "the value of the attribute entry holding the ACL (SGI_ACL_FILE or SGI_ACL_DEFAULT) of inode I"),
    "parent": ("field", "the value of a parent-pointer attribute entry of inode I (INCOMPAT_PARENT)"),
    "rt": ("field", "a block of the realtime bitmap or summary file: the block mapping file offset <n> of sb_rbmino or sb_rsumino (with realtime groups, of the rtbitmap or rtsummary inode of group g in the metadata directory)"),
    "rtbt": ("field", "a block of the rt rmap or rt refcount btree of realtime group g: the root in the fork of that group's metadata inode, deeper blocks named by pointers of the parent"),
    "log": ("field", "log record n: internal log at byte sb_logstart * sb_blocksize (basic blocks of 512 bytes, header magic 0xFEEDbabe); external log at byte 0 of the log device; items follow the record header inside the record"),
    "legacy-ts": ("field", "the timestamp fields of inode N (di_atime, di_mtime, di_ctime): inside the inode, per the inode formula"),
    "fsid": ("field", "the superblock UUID (sb_uuid) of AG k, per the superblock formula"),
}
MAP = {}


def add(cls, *names):
    for n in names:
        assert n not in MAP, n
        MAP[n] = cls


add("sb", "xfs_dsb", "xfs_sb")
add("agf", "xfs_agf")
add("agi", "xfs_agi")
add("agfl", "xfs_agfl")
add("rtsb", "xfs_rtsb")
add("inode", "xfs_dinode")
add("fork-root", "xfs_bmdr_block")
add("extent", "xfs_bmbt_rec", "xfs_bmbt_key")
add("bmbt", "xfs_btree_block", "xfs_btree_block_lhdr", "xfs_btree_block_shdr", "xfs_btree_ptr")
add("ag-btree", "xfs_alloc_rec", "xfs_inobt_rec", "xfs_inobt_key", "xfs_rmap_rec", "xfs_rmap_key", "xfs_refcount_rec", "xfs_refcount_key")
add("dir", "xfs_da3_blkinfo", "xfs_da3_intnode", "xfs_da3_node_hdr", "xfs_da_blkinfo", "xfs_da_intnode", "xfs_da_node_entry",
    "xfs_da_node_hdr", "xfs_dir2_block_tail", "xfs_dir2_data_entry", "xfs_dir2_data_free", "xfs_dir2_data_hdr", "xfs_dir2_data_unused",
    "xfs_dir2_free", "xfs_dir2_free_hdr", "xfs_dir2_leaf", "xfs_dir2_leaf_entry", "xfs_dir2_leaf_hdr", "xfs_dir2_leaf_tail",
    "xfs_dir3_blk_hdr", "xfs_dir3_data_hdr", "xfs_dir3_free", "xfs_dir3_free_hdr", "xfs_dir3_leaf", "xfs_dir3_leaf_hdr")
add("dir-sf", "xfs_dir2_sf_entry", "xfs_dir2_sf_hdr")
add("attr", "xfs_attr3_leaf_hdr", "xfs_attr3_leafblock", "xfs_attr3_rmt_hdr", "xfs_attr_leaf_entry", "xfs_attr_leaf_hdr",
    "xfs_attr_leaf_map", "xfs_attr_leaf_name_local", "xfs_attr_leaf_name_remote", "xfs_attr_leafblock")
add("attr-sf", "xfs_attr_sf_entry", "xfs_attr_sf_hdr")
add("symlink", "xfs_dsymlink_hdr")
add("dquot", "xfs_disk_dquot", "xfs_dqblk")
add("acl", "xfs_acl", "xfs_acl_entry")
add("parent", "xfs_parent_rec")
add("rt", "xfs_rtbuf_blkinfo", "xfs_rtword_raw", "xfs_suminfo_raw")
add("rtbt", "xfs_rtrefcount_root", "xfs_rtrmap_root")
add("log", "xlog_op_header", "xlog_rec_ext_header", "xlog_rec_header", "xfs_attrd_log_format", "xfs_attri_log_format",
    "xfs_bud_log_format", "xfs_buf_log_format", "xfs_bui_log_format", "xfs_cud_log_format", "xfs_cui_log_format",
    "xfs_dq_logformat", "xfs_efd_log_format", "xfs_efd_log_format_32", "xfs_efd_log_format_64", "xfs_efi_log_format",
    "xfs_efi_log_format_32", "xfs_efi_log_format_64", "xfs_extent", "xfs_extent_32", "xfs_extent_64", "xfs_icreate_log",
    "xfs_inode_log_format", "xfs_inode_log_format_32", "xfs_log_dinode", "xfs_log_legacy_timestamp", "xfs_map_extent",
    "xfs_phys_extent", "xfs_qoff_logformat", "xfs_rud_log_format", "xfs_rui_log_format", "xfs_trans_header",
    "xfs_unmount_log_format", "xfs_xmd_log_format", "xfs_xmi_log_format")
add("legacy-ts", "xfs_legacy_timestamp")
add("fsid", "xfs_fsid")
# in the list but not on disk: ioctl and in-core structs, and the xfs_metadump wrapper (out of scope, run-facts)
EXCLUDE = {"dioattr", "getbmap", "getbmapx", "xfs_ag_geometry", "xfs_alloc_rec_incore", "xfs_attrlist", "xfs_attrlist_cursor",
           "xfs_attrlist_ent", "xfs_bulk_ireq", "xfs_bulkstat", "xfs_bulkstat_req", "xfs_error_injection", "xfs_fs_eofblocks",
           "xfs_fsop_counts", "xfs_fsop_geom", "xfs_fsop_geom_v4", "xfs_fsop_resblks", "xfs_getparents", "xfs_getparents_by_handle",
           "xfs_getparents_rec", "xfs_growfs_log", "xfs_inobt_rec_incore", "xfs_inumbers", "xfs_inumbers_req", "xfs_owner_info",
           "xfs_rtgroup_geometry", "xfs_scrub_metadata", "xfs_scrub_vec", "xfs_scrub_vec_head", "xfsprogs:mdrestore_headers",
           "xfsprogs:xfs_meta_extent", "xfsprogs:xfs_metablock", "xfsprogs:xfs_metadump_header"}
# (structure, locator class, locator text, kind, pointer) for structures with no struct of their own
EXTRA = [
    ("AG header", "agf", "the header of AG k: four sectors from byte k * sb_agblocks * sb_blocksize (superblock, AGF, AGI, AGFL, each sb_sectsize bytes)", "fixed", "xfs-documentation:design/XFS_Filesystem_Structure/allocation_groups.asciidoc"),
    ("backup superblock", "sb", "the backup superblock of AG k (k >= 1): byte k * sb_agblocks * sb_blocksize", "fixed", None),
    ("AGFL slot", "agfl", "free-list slot i of the AGFL of AG k: the AGFL sector plus (v5) a 36-byte header, then 4-byte block numbers", "fixed", None),
    ("bnobt block", "ag-btree", "a block of the by-block-number free space btree of AG k: root agf_roots[0] of the AGF of AG k", "field", None),
    ("cntbt block", "ag-btree", "a block of the by-size free space btree of AG k: root agf_roots[1] of the AGF of AG k", "field", None),
    ("inobt block", "ag-btree", "a block of the inode btree of AG k: root agi_root of the AGI of AG k", "field", None),
    ("finobt block", "ag-btree", "a block of the free inode btree of AG k: root agi_free_root of the AGI of AG k", "field", None),
    ("rmapbt block", "ag-btree", "a block of the reverse mapping btree of AG k: root agf_roots[2] of the AGF of AG k", "field", None),
    ("refcountbt block", "ag-btree", "a block of the refcount btree of AG k: root agf_refcount_root of the AGF of AG k", "field", None),
    ("inode chunk", "inode", "the 64-inode chunk of AG k starting at the inode named by an inobt record: the inode formula for its first inode", "field", None),
    ("inode core", "inode", "the first 100 (v1/v2) or 176 (v3) bytes of inode N: the inode formula", "field", None),
    ("data fork", "inode", "the data fork of inode N: after the inode core, up to di_forkoff * 8 (or the inode end)", "field", None),
    ("attr fork", "inode", "the attr fork of inode N: di_forkoff * 8 bytes into the literal area", "field", None),
    ("bmbt block", "bmbt", "a block of the bmap btree of inode N (long-format btree block)", "field", None),
    ("data block", "extent", "a data block of inode N: the block mapping file offset <n> of the inode (extent records of the data fork)", "field", None),
    ("directory data block", "dir", "the directory data block at file offset <n> of the directory inode of path P (below 32 GiB)", "field", None),
    ("directory leaf block", "dir", "the directory leaf or node block at file offset <n> of the directory inode of path P (from 32 GiB)", "field", None),
    ("directory free block", "dir", "the directory free-index block at file offset <n> of the directory inode of path P (from 64 GiB)", "field", None),
    ("attribute leaf block", "attr", "the attribute leaf or node block at file offset <n> of the attr fork of inode I", "field", None),
    ("remote attribute block", "attr", "the remote value blocks of attribute entry N of inode I: the blocks named by the remote entry (valueblk) in the attribute leaf", "field", None),
    ("symlink block", "symlink", "the remote symlink block at file offset <n> of the symlink inode", "field", None),
    ("quota file block", "dquot", "a block of the quota inode: the block mapping file offset <n> of sb_uquotino, sb_gquotino or sb_pquotino", "field", None),
    ("realtime bitmap block", "rt", "the block mapping file offset <n> of sb_rbmino (the rt bitmap word of extent n)", "field", None),
    ("realtime summary block", "rt", "the block mapping file offset <n> of sb_rsumino", "field", None),
    ("realtime group header", "rtsb", "the header of realtime group g: block 0 of the group (a copy of the realtime superblock), at realtime block g * sb_rgblocks", "fixed", None),
    ("metadir inode", "inode", "a metadata directory inode (v5 metadir): sb_metadirino is the root; its entries (rtgroups, quota, rtbitmap, rtsummary, rmap, refcount inodes) are found by path from it as for a directory, then the inode formula", "field", None),
    ("realtime data extent", "rt", "realtime extent n of the realtime device: byte n * sb_rextsize * sb_blocksize", "fixed", None),
    ("log block", "log", "basic block n (512 bytes) of the log: internal at byte sb_logstart * sb_blocksize + n * 512, external at byte n * 512 of the log device", "field", None),
    ("log record header", "log", "log record n: its first basic block (header magic 0xFEEDbabe)", "field", None),
    ("external log device", "log", "byte 0 of the external log device (the log file named by mount -o logdev or mkfs -l logdev)", "fixed", None),
    ("internal log", "log", "the internal log: starts at byte sb_logstart * sb_blocksize of the data device (sb_logstart is a filesystem block number, AG-relative blocks resolved by the block formula) and is sb_logblocks blocks long; basic blocks of 512 bytes; the head and tail are found by scanning for header magic 0xFEEDbabe (h_magicno) and the largest h_cycle", "field", None),
    ("external log", "log", "the external log: byte 0 of the log device (mount -o logdev, mkfs -l logdev); there sb_logstart is 0 and the log runs sb_logblocks blocks; same record layout as the internal log", "fixed", None),
    ("log start", "log", "the first basic block of the log: byte sb_logstart * sb_blocksize (internal) or byte 0 of the log device (external); log block 0 may be a record header or hold the log cycle number only before the first record", "field", None),
    ("log record n", "log", "log record n: counted from the tail of the log (the record of the tail LSN, h_tail_lsn of the head record, is record 0) in log order, wrapping at the end of the log; or by LSN, where record header LSN = (h_cycle << 32) | basic block number of its header; byte = log start + 512 * (basic block). Record size in basic blocks: hblks header blocks (1 when h_size <= 32768 or the log is v1; else ceil(h_size / 32768), the extended headers included, 1 header block + (hblks - 1) extended header blocks) plus the data: BTOBB(h_len) basic blocks; the next record starts at header block + hblks + BTOBB(h_len), wrapping to log block 0 at the end of the log", "field", None),
    ("log record data", "log", "the data of log record n: starts hblks basic blocks after the record header (512 * hblks bytes), h_len bytes of op headers and item bodies; the first 4 bytes of each basic block are replaced by the cycle number (h_cycle_data[] of the record and extended headers hold the originals); a field edit in log data spells offsets after this replacement or addresses the saved word in h_cycle_data", "field", None),
    ("record header", "log", "the record header (xlog_rec_header, 512 bytes, header magic 0xFEEDbabe) of log record n: the first basic block of the record; h_len is the byte length of the data, h_num_logops the number of op headers, h_crc the CRC-32C of the header, extended headers and data (v2 logs, h_fmt XLOG_FMT_LINUX_LE), h_size the log buffer size, which fixes hblks", "field", None),
    ("extended header", "log", "extended header k of log record n (xlog_rec_ext_header, v2 logs with h_size > 32768): k = 1 .. hblks - 1; basic block k after the record header block, with xh_cycle and xh_cycle_data[] for the data basic blocks 32 * k .. 32 * k + 31 of the record (the record header holds those of data blocks 0 .. 31)", "field", None),
    ("op header", "log", "op header m of log record n (xlog_op_header, 12 bytes): m = 0 .. h_num_logops - 1; the first at offset 0 of the data, each next one after the previous op header plus its oh_len bytes of body (no padding between ops; an op may span the record boundary via continuation flags XLOG_CONTINUE_TRANS and XLOG_WAS_CONT_TRANS); the item body of the op follows its op header", "field", None),
    ("log transaction header", "log", "the first op of a transaction: op header (oh_flags 0) followed by xfs_trans_header (XFS_TRANS_HEADER_MAGIC 0x5452414e, 16 bytes), after which come the item ops of the transaction; the transaction ends at an op with XLOG_COMMIT_TRANS", "field", None),
    ("inode log item", "log", "the body of the op of an inode item in transaction of op header m: xfs_inode_log_format (ilf_type XFS_LI_INODE 0x123b), then the data forks and the xfs_log_dinode (v3: 176 bytes) as the ilf_fields flags select (ILOG_CORE, ILOG_DDATA, ILOG_DEXT, ILOG_DBROOT, ILOG_ADATA, ILOG_AEXT, ILOG_ABROOT), each an op of its own", "field", None),
    ("buffer log item", "log", "the body of the op of a buffer item (xfs_buf_log_format, blf_type XFS_LI_BUF 0x123c, blf_map_size 32-bit words of dirty bitmap in blf_data_map), followed by one op per dirty region of 128 bytes chunks (XFS_BLF_CHUNK) in bitmap order; blf_blkno is the daddr of the buffer, blf_len its basic blocks; the buffer is then replayed to that address", "field", None),
    ("efi log item", "log", "the extent free intent item (xfs_efi_log_format, XFS_LI_EFI 0x1236; efi_nextents of xfs_extent, 16 bytes each; the 32 and 64 bit forms xfs_efi_log_format_32 and xfs_efi_log_format_64 by size; XFS_LI_EFI_RT for the realtime device)", "field", None),
    ("efd log item", "log", "the extent free done item (xfs_efd_log_format, XFS_LI_EFD 0x1237; efd_efi_id names the efi_id of the intent it completes; efd_nextents extents; XFS_LI_EFD_RT for realtime)", "field", None),
    ("rui log item", "log", "the reverse-mapping update intent (xfs_rui_log_format, XFS_LI_RUI 0x1240; rui_nextents of xfs_map_extent)", "field", None),
    ("rud log item", "log", "the reverse-mapping update done item (xfs_rud_log_format, XFS_LI_RUD 0x1241; rud_rui_id names the rui_id)", "field", None),
    ("cui log item", "log", "the refcount update intent (xfs_cui_log_format, XFS_LI_CUI 0x1242; cui_nextents of xfs_phys_extent)", "field", None),
    ("cud log item", "log", "the refcount update done item (xfs_cud_log_format, XFS_LI_CUD 0x1243; cud_cui_id names the cui_id)", "field", None),
    ("bui log item", "log", "the bmap update intent (xfs_bui_log_format, XFS_LI_BUI 0x1244; bui_nextents of xfs_map_extent)", "field", None),
    ("bud log item", "log", "the bmap update done item (xfs_bud_log_format, XFS_LI_BUD 0x1245; bud_bui_id names the bui_id)", "field", None),
    ("xmi log item", "log", "the file mapping exchange intent (xfs_xmi_log_format, XFS_LI_XMI 0x1248) of the op after its op header", "field", None),
    ("xmd log item", "log", "the file mapping exchange done item (xfs_xmd_log_format, XFS_LI_XMD 0x1249; xmd_xmi_id names the xmi_id)", "field", None),
    ("attri log item", "log", "the logged attribute intent (xfs_attri_log_format, XFS_LI_ATTRI 0x1246) followed by an op for the name and an op for the value", "field", None),
    ("attrd log item", "log", "the logged attribute done item (xfs_attrd_log_format, XFS_LI_ATTRD 0x1247; names the alfi_id of the intent)", "field", None),
    ("icreate log item", "log", "the inode chunk create item (xfs_icreate_log, XFS_LI_ICREATE 0x123f): ic_agno, ic_agbno, ic_count, ic_isize, ic_length, ic_gen", "field", None),
    ("dquot log item", "log", "the dquot item (xfs_dq_logformat, XFS_LI_DQUOT 0x123d) followed by an op with the xfs_disk_dquot", "field", None),
    ("quotaoff log item", "log", "the quota-off item (xfs_qoff_logformat, XFS_LI_QUOTAOFF 0x123e; qf_flags)", "field", None),
    ("unmount record", "log", "the unmount record: a record of one op whose op header has oh_flags XLOG_UNMOUNT_TRANS (0x20) and whose body is xfs_unmount_log_format (u16 magic XLOG_UNMOUNT_TYPE 0x556e, pad1, pad2, pad3), 8 bytes with its op; a log whose last record is it is clean", "field", None),
    ("block", "sb", "a whole block of the data device: block b at byte b * sb_blocksize (AG-relative block agno, agbno is block agno * sb_agblocks + agbno)", "fixed", None),
    ("sector", "sb", "a whole sector of the data device: sector s at byte s * sb_sectsize", "fixed", None),
]


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--structs", default=".corpus-work/xfs/anchors/struct-fields/struct-fields.tsv")
    ap.add_argument("--out", default="catalog/xfs/locators.tsv")
    args = ap.parse_args()
    refs = {}
    with open(args.structs, encoding="utf-8", newline="") as f:
        rd = list(csv.reader(f, delimiter="\t", quoting=csv.QUOTE_NONE))
    head = rd[0]
    if "group" not in head or "ref" not in head:
        sys.exit(f"unexpected header {head}")
    gi, ri = head.index("group"), head.index("ref")
    for r in rd[1:]:
        if len(r) > ri and r[gi]:
            refs.setdefault(r[gi], r[ri])
    unknown = sorted(set(refs) - set(MAP) - EXCLUDE)
    stale = sorted((set(MAP) | EXCLUDE) - set(refs))
    if unknown or stale:
        sys.exit(f"struct list changed: unmapped={unknown} not-in-list={stale}")
    rows = []
    for name in sorted(MAP):
        kind, loc = L[MAP[name]]
        rows.append((name, "", loc, kind, refs[name]))
    first = {c: next((refs[n] for n in sorted(MAP) if MAP[n] == c), "") for c in L}
    for name, cls, loc, kind, ptr in EXTRA:
        rows.append((name, "", loc, kind, ptr or first[cls]))
    names = [r[0] for r in rows]
    if len(set(names)) != len(names) or len(rows) != len(MAP) + len(EXTRA):
        sys.exit("self-check: duplicate structure names or row count mismatch")
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    with open(args.out, "w", encoding="utf-8", newline="\n") as f:
        f.write("structure\tsize\tlocator\tkind\tpointer\n")
        for r in rows:
            f.write("\t".join(r) + "\n")
    print(f"rows={len(rows)} structs={len(MAP)} extra={len(EXTRA)} excluded={len(EXCLUDE)}")


if __name__ == "__main__":
    main()
