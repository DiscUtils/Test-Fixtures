# Trace: reader-kernel-attr (Linux v7.3, fs/xfs)

Pointers: `linux:fs/xfs/<path>:<line> <symbol>`; "~" = within a few lines. EFSCORRUPTED is -EUCLEAN; EFSBADCRC is a distinct code that also reaches userspace as EUCLEAN (user-space errno `unobserved`). No older era was asked for; older forms are `unobserved`.
Outcome words follow rules.md section 3: an attr-fork fault never refuses the mount. It shows when the inode or its attribute blocks are read (open, stat, getfattr, listxattr), so the usual outcome is an error on that access, with the rest of the volume readable, also with `ro`. Switches: CONFIG_XFS_SUPPORT_V4 (v4 mount), CONFIG_XFS_POSIX_ACL (the `system.posix_acl_*` listing and handlers; the on-disk form is unchanged). CONFIG_XFS_DEBUG is off on the standard host, so ASSERTs do not fire.

## read path: overview and dispatch
- Get: `xfs_attr_get` returns -EIO if the fs is shut down (linux:fs/xfs/libxfs/xfs_attr.c:~805 xfs_attr_get; the -EIO test is at the head of the function). The fork form then decides: shortform (`xfs_attr_shortform_getvalue`, linux:fs/xfs/libxfs/xfs_attr_leaf.c:1025), single leaf block, or node (`xfs_attr_is_leaf`, linux:fs/xfs/libxfs/xfs_attr.c:82). The form follows the extent map (one extent at file block 0 = leaf), not any magic. Branch lines of `xfs_attr_node_get`: unobserved.
- List: `xfs_attr_list` returns -EIO if shut down (linux:fs/xfs/xfs_attr_list.c:~585 xfs_attr_list); `xfs_vn_listxattr` returns -EIO if the attr fork is zapped (linux:fs/xfs/xfs_xattr.c:~320 xfs_vn_listxattr).
- Inode load: `xfs_iformat_attr_fork` runs only when di_forkoff != 0 (linux:fs/xfs/libxfs/xfs_inode_buf.c:265 xfs_inode_from_disk; linux:fs/xfs/libxfs/xfs_inode_fork.c:335 xfs_iformat_attr_fork). An error there zaps the attr fork (:370 xfs_ifork_zap_attr) and the inode read fails.

## check: dinode forkoff and aformat (xfs_dinode_verify)
- di_forkoff nonzero: DEV data format needs forkoff == 1 (roundup(sizeof xfs_dev_t, 8) >> 3); META_BTREE needs metadir and parent features; LOCAL, EXTENTS and BTREE need forkoff < XFS_LITINO >> 3; any other di_format fails (linux:fs/xfs/libxfs/xfs_inode_buf.c:484 xfs_dinode_verify_forkoff). Outcome: inode verifier failure at read, -EFSCORRUPTED on every access to that inode; the mount is unaffected unless it is a metadata inode read at mount.
- forkoff nonzero: `xfs_dinode_verify_fork(dip, mp, XFS_ATTR_FORK)` checks the format-specific extent and btree-root sizes (linux:fs/xfs/libxfs/xfs_inode_buf.c:716 xfs_dinode_verify). Body of that helper: unobserved.
- forkoff zero: di_aformat must be 0 or EXTENTS, and di_anextents must be 0, else fail (linux:fs/xfs/libxfs/xfs_inode_buf.c:722-736 xfs_dinode_verify).
- Attr fork format other than LOCAL, EXTENTS, BTREE (device, uuid, undefined): -EFSCORRUPTED, inode marked sick (linux:fs/xfs/libxfs/xfs_inode_fork.c:361 xfs_iformat_attr_fork).

## check: shortform verifier (xfs_attr_shortform_verify)
Called at inode load for a LOCAL attr fork (linux:fs/xfs/libxfs/xfs_inode_fork.c:352 xfs_ifork_verify_local_attr) and on write. Failure -> inode load -EFSCORRUPTED, attr fork zapped. Fails on:
- fork size below sizeof(hdr) (4); an entry whose fixed part reaches the fork end; namelen 0; next entry beyond the end; flags with bits outside XFS_ATTR_NSP_ONDISK_MASK (ROOT, SECURE, PARENT; so LOCAL 0x01 and INCOMPLETE 0x80 fail in shortform); more than one namespace bit (linux:fs/xfs/libxfs/xfs_attr.c:1615 xfs_attr_check_namespace, hweight < 2); the last entry's end not equal to the fork end (linux:fs/xfs/libxfs/xfs_attr_leaf.c:1153 xfs_attr_shortform_verify).
- Not checked here: hdr.totsize against the fork size (the verifier uses the inode's fork size, `xfs_dfork_attr_shortform_size`), name bytes. A totsize or count mismatch is caught only through the end-pointer test; use of totsize elsewhere: unobserved.
- List of shortform: per entry `xfs_attr_namecheck` (one namespace bit, namelen < 256, no NUL, parent names through the dir namecheck); false -> -EFSCORRUPTED, fork marked sick (linux:fs/xfs/xfs_attr_list.c:~86 xfs_attr_shortform_list). The sorted-buffer path also tests entry pointer inside the fork and the namespace (:~180-191).
- Lookup (`xfs_attr_shortform_getvalue`) scans in insertion order (no hash order); a miss -> -ENOATTR (linux:fs/xfs/libxfs/xfs_attr_leaf.c:1025).
- Conversion to leaf rechecks the namespace, -EFSCORRUPTED (linux:fs/xfs/libxfs/xfs_attr_leaf.c:1092 xfs_attr_shortform_to_leaf); a write path.

## check: shortform size fit (xfs_attr_shortform_bytesfit)
Write side: bytes > XFS_LITINO -> 0 (no fit); DEV format forkoff fixed at 1; a request not larger than the current attr fork always fits; otherwise forkoff may move only where attr2 applies (linux:fs/xfs/libxfs/xfs_attr_leaf.c:706 xfs_attr_shortform_bytesfit). A reader never rejects a fork for a non-optimal forkoff. Rest of the function (attr2 branch, default offset): unobserved.

## check: attr leaf verifier (xfs_attr3_leaf_verify)
Read verifier (linux:fs/xfs/libxfs/xfs_attr_leaf.c:518 xfs_attr3_leaf_read_verify): on v5 a bad CRC (XFS_ATTR3_LEAF_CRC_OFF) -> -EFSBADCRC; otherwise the structure check -> -EFSCORRUPTED. The read returns that error with the buffer marked corrupt; mount unaffected. v4 has no CRC. Checks in order (linux:fs/xfs/libxfs/xfs_attr_leaf.c:382 xfs_attr3_leaf_verify):
1. `xfs_da3_blkinfo_verify` (linux:fs/xfs/libxfs/xfs_da_btree.c:198): magic accepted by the buf ops (0xfbee or 0x3bee, via `xfs_verify_magic16`, which takes only the one matching the superblock's v4 or v5 form, so a v4 magic on a v5 fs fails); on v5 also uuid == sb_meta_uuid, blkno == the buffer's disk address, LSN passes `xfs_log_check_lsn`.
2. firstused <= blksize and >= the header size (v4 32, v5 80 bytes).
3. entries array end (header + count * 8) <= firstused.
4. each entry, `xfs_attr3_leaf_verify_entry` (linux:fs/xfs/libxfs/xfs_attr_leaf.c:296): hashval not below the previous; nameidx >= firstused and < blksize; LOCAL: entry within the buffer, namelen != 0, entry end <= block end; remote: same, plus valueblk != 0 unless INCOMPLETE.
5. freemap[0..2]: base and size each <= blksize and multiples of 4, base + size without 16-bit overflow and <= blksize.
6. `xfs_attr_leaf_ichdr_freemaps_verify` (linux:fs/xfs/libxfs/xfs_attr_leaf.c:107): nonzero-size freemaps do not overlap each other and do not start before the entries array end.
- Not checked by the verifier: count against usedbytes, usedbytes, the `holes` flag, entry flag combinations (ROOT with SECURE, reserved bits, PARENT without the feature), pad2, forw and back, name bytes. Some are caught at list by the namecheck (below); xfs_repair is stricter (see the reader-repair traces).
- A leaf with count 0 is accepted (comment at linux:fs/xfs/libxfs/xfs_attr_leaf.c:~367).
- After the read, `xfs_attr3_leaf_header_check` (linux:fs/xfs/libxfs/xfs_attr_leaf.c:~545): on v5 the magic must be 0x3bee and hdr owner == the inode number; fail -> buffer marked corrupt, fork marked sick, -EFSCORRUPTED (`xfs_attr3_leaf_read`, :~565).
- The write verifier fails with -EFSCORRUPTED (the write is refused); a read-only mount does not reach it.

## check: leaf lookup (xfs_attr3_leaf_lookup_int)
count >= blksize/8 -> -EFSCORRUPTED; a binary-search probe outside [0, count), or span <= 4 not reached with a hash mismatch -> -EFSCORRUPTED, buffer marked corrupt (linux:fs/xfs/libxfs/xfs_attr_leaf.c:2558 xfs_attr3_leaf_lookup_int, errors at :2580, :2600, :2605). The search compares hash, then name, namelen and the namespace flags, so the same name in two namespaces is two entries. A miss -> -ENOATTR. Duplicate hashvals are allowed. Code of the name and namespace compare: unobserved.

## check: leaf list namecheck (xfs_attr3_leaf_list_int)
For every listed entry `xfs_attr_namecheck(entry->flags, name, namelen)`; false -> -EFSCORRUPTED, fork marked sick (linux:fs/xfs/xfs_attr_list.c:~515 xfs_attr3_leaf_list_int). The check: at most one namespace bit; namelen < 256; no NUL; PARENT entries via `xfs_parent_namecheck` (no INCOMPLETE, then `xfs_dir2_namecheck`: no '/' and no NUL) (linux:fs/xfs/libxfs/xfs_attr.c:1622 xfs_attr_namecheck; linux:fs/xfs/libxfs/xfs_parent.c:56 xfs_parent_namecheck). Slash and 0xff bytes in a non-parent name are allowed. `getxattr` by name never runs this check; `listxattr` does, so one bad entry fails the whole list.
- Listing hides PARENT entries (XFS_ATTR_PRIVATE_NSP_MASK, linux:fs/xfs/xfs_xattr.c:~262 xfs_xattr_put_listent). Whether INCOMPLETE entries are skipped in list: unobserved (line not read).
- A PARENT bit on a filesystem without the parent feature: no leaf-verifier test; no other reader test seen: unobserved.

## check: da node verifier (xfs_da3_node_verify)
`xfs_da3_node_read_verify` dispatches on the on-disk magic (linux:fs/xfs/libxfs/xfs_da_btree.c:331): 0x3ebe -> CRC (-EFSBADCRC) then node verify; 0xfebe -> node verify; attr leaf magics -> swaps to the attr leaf ops and verifies as a leaf; dir leafn magics -> dir ops; any other magic -> -EFSCORRUPTED. Node verify (linux:fs/xfs/libxfs/xfs_da_btree.c:221 xfs_da3_node_verify): blkinfo checks (as in the leaf), level 0 fails, level > XFS_DA_NODE_MAXDEPTH (5) fails, count 0 fails, count above both the dir and attr node_ents fails. Hash order of node entries is not checked ("XXX: hash order check?"). forw and back are not checked.
- Header check (`xfs_da3_node_header_check`, linux:fs/xfs/libxfs/xfs_da_btree.c:256): v5 magic must be 0x3ebe and owner == the inode, else -EFSCORRUPTED, fork sick.
- List walk: node 'before' pointer back to block 0 -> -EFSCORRUPTED (linux:fs/xfs/xfs_attr_list.c:~286 xfs_attr_node_list_lookup); a block reached that is not a leaf at expected level 0 -> buffer marked corrupt, fork sick, -EFSCORRUPTED (:~300).
- Lookup walk (`xfs_da3_node_lookup_int`): level mismatch and hole handling: unobserved (lines not read). Loops in forw/back or 'before' pointers: not detected by the verifier; list follows `forw` until 0; loop handling: unobserved.

## check: remote value block verifier (xfs_attr3_rmt_verify)
Read: `xfs_attr_rmtval_get` maps rmtblkcnt blocks from rmtblkno with `xfs_bmapi_read`, reads each extent with `xfs_attr3_rmt_buf_ops`, copies out per block (linux:fs/xfs/libxfs/xfs_attr_remote.c:396 xfs_attr_rmtval_get). A verifier error is returned and the fork marked sick; ENODATA is mapped to EIO. A hole or delalloc mapping hits only an ASSERT; the non-debug result is `unobserved`.
- v4: no header, no checksum; raw bytes, `XFS_B_TO_FSB(valuelen)` blocks (linux:fs/xfs/libxfs/xfs_attr_remote.c:61 xfs_attr3_rmt_blocks). No verifier outcome exists; garbage is returned silently.
- v5 per block (linux:fs/xfs/libxfs/xfs_attr_remote.c:104 xfs_attr3_rmt_verify; :135 __xfs_attr3_rmt_read_verify): CRC at XFS_ATTR3_RMT_CRC_OFF -> -EFSBADCRC; magic 'XATR' (XFS_ATTR3_RMT_MAGIC); uuid == sb_meta_uuid; rm_blkno == the block's disk address; rm_bytes <= blksize - 56; rm_offset + rm_bytes <= XFS_XATTR_SIZE_MAX (65536); rm_owner != 0; otherwise -EFSCORRUPTED. Payload per block is blksize - 56 (linux:fs/xfs/libxfs/xfs_attr_remote.c:48 xfs_attr3_rmt_buf_space).
- Copy-out (`xfs_attr3_rmt_hdr_ok`, linux:fs/xfs/libxfs/xfs_attr_remote.c:81): rm_blkno, rm_offset (== bytes copied so far), rm_bytes (== bytes expected from this block) and rm_owner == the inode, else -EFSCORRUPTED (from `xfs_attr_rmtval_copyout`, :~157).
- Cross-linked values: each is read by its own blkno; the owner, blkno and offset tests apply per block; further outcome unobserved.
- valuelen above 65536 in a remote entry, and valueblk beyond the fork: not rejected by the verifier; the get path outcome is `unobserved`.

## check: namespace mapping and listing (xfs_xattr handlers)
- `user.` -> flags 0; `trusted.` -> XFS_ATTR_ROOT (0x02); `security.` -> XFS_ATTR_SECURE (0x04); PARENT 0x08 never exposed; LOCAL 0x01 and INCOMPLETE 0x80 are storage bits (linux:fs/xfs/xfs_xattr.c:193 xfs_xattr_user_handler; linux:fs/xfs/libxfs/xfs_da_format.h:717 XFS_ATTR_PARENT_BIT).
- `system.posix_acl_access` and `_default` are served by `xfs_get_acl`; the two ROOT-namespace names `SGI_ACL_FILE` and `SGI_ACL_DEFAULT` are listed as those names (even without CAP_SYS_ADMIN); every other ROOT entry is hidden without CAP_SYS_ADMIN (linux:fs/xfs/xfs_xattr.c:273 xfs_xattr_put_listent). Note: the ROOT-flag SGI_ACL entry is listed twice with CONFIG_XFS_POSIX_ACL for a capable caller (once as system.posix_acl_*, once as trusted.SGI_ACL_FILE); unobserved on a real mount.
- A `user.SGI_ACL_FILE` entry (flags 0) is an ordinary user attribute, not an ACL.
- Other `system.*` names have no xfs handler: refused by the VFS (generic code, unobserved).
- Name hash: `xfs_da_hashname` over the name bytes only, not the namespace (linux:fs/xfs/libxfs/xfs_da_btree.c xfs_da_hashname; line unobserved).

## check: local versus remote threshold (xfs_attr_leaf_newentsize)
A write rule; a reader follows the entry's LOCAL flag. An attribute is local when `xfs_attr_leaf_entsize_local(namelen, valuelen) < xfs_attr_leaf_entsize_local_max(blksize)` (linux:fs/xfs/libxfs/xfs_attr_leaf.c:2916 xfs_attr_leaf_newentsize). The max formula (about a third of the block): unobserved. A valid entry with an unusually large local value reads normally.

## check: ACL value (xfs_acl_from_disk)
`xfs_get_acl` reads the ROOT attribute with a buffer of XFS_ACL_MAX_SIZE; absent -> no ACL; other errors are returned (linux:fs/xfs/xfs_acl.c:130 xfs_get_acl). Then `xfs_acl_from_disk` (linux:fs/xfs/xfs_acl.c:31 xfs_acl_from_disk):
- len < 4 -> -EFSCORRUPTED (with a corruption message).
- acl_cnt above XFS_ACL_MAX_ENTRIES (v5: (65536 - 4) / 12 = 5461; v4: 25) or 4 + 12 * cnt != len -> -EFSCORRUPTED (linux:fs/xfs/libxfs/xfs_format.h:2010 XFS_ACL_MAX_ENTRIES).
- Per entry, tag (be32): USER 0x02 and GROUP 0x08 take ae_id as a uid or gid; USER_OBJ 0x01, GROUP_OBJ 0x04, MASK 0x10 and OTHER 0x20 ignore ae_id; any other tag -> -EINVAL (not EFSCORRUPTED).
- ae_perm is copied as 16 bits with no mask to rwx; ae_pad is never read (silent). ae_id 0xffffffff on USER or GROUP maps through `make_kuid` unchecked. Duplicate entries or missing required entries are not validated here; later VFS use is `unobserved`.
- acl_cnt 0 with len 4: accepted as an empty ACL.
- Write: a minimal ACL (equal to the mode bits) is folded into di_mode by `posix_acl_update_mode` and the xattr is not stored/removed (linux:fs/xfs/xfs_acl.c:~255 xfs_set_acl; `unobserved` whether it removes an existing one: `__xfs_set_acl` with a NULL acl removes it, :~190). More entries than the maximum -> -E2BIG. `xfs_acl_to_disk` writes ae_id 0xffffffff for non-USER/GROUP tags and ae_pad 0 (linux:fs/xfs/xfs_acl.c:100 xfs_acl_to_disk). A default ACL on a non-directory -> -EACCES when nonempty (:~170 __xfs_set_acl).
- Mode coupling: `xfs_set_acl` writes the ACL attribute first, then di_mode in a second transaction (`xfs_acl_set_mode`); two transactions, so a crash between them leaves ACL and mode disagreeing (linux:fs/xfs/xfs_acl.c:~210 xfs_set_acl).
- The ACL is read through the same `xfs_attr_get` for shortform, local-leaf and remote storage; the storage form changes nothing in the ACL decode.

## check: parent pointer entries (xfs_parent.c)
- Entry: flags XFS_ATTR_PARENT (0x08), local; name = the dirent name; value = xfs_parent_rec {p_ino be64, p_gen be32}, 12 bytes (linux:fs/xfs/libxfs/xfs_da_format.h:902 xfs_parent_rec). Leaf hashval = dir name hash XOR hi32(p_ino) XOR lo32(p_ino) (linux:fs/xfs/libxfs/xfs_parent.c:100 xfs_parent_hashval).
- `xfs_parent_namecheck`: INCOMPLETE invalid, else dir namecheck (linux:fs/xfs/libxfs/xfs_parent.c:56). `xfs_parent_valuecheck`: feature absent invalid; valuelen != 12 invalid; p_ino must pass `xfs_verify_dir_ino`; p_gen not checked (linux:fs/xfs/libxfs/xfs_parent.c:73 xfs_parent_valuecheck).
- The normal mount-and-read path does not verify parent pointers: they are hidden from listxattr and have no getxattr handler. Outcome of a bad pointer value on a read-only mount: silent. Via list: only the name check above (-EFSCORRUPTED for a name with '/', NUL or INCOMPLETE). Callers of the value check (intent recovery, scrub): unobserved here.
- The PARENT incompat feature (0x80) is checked at mount by the superblock verifier (other unit); the leaf verifier does not test it.
- Maintenance (write): `xfs_parent_addname` :189, `xfs_parent_removename` :215, `xfs_parent_replacename` :237 (linux:fs/xfs/libxfs/xfs_parent.c) through logged ATTRI intents. Link count against pointer count and p_gen against the parent's generation: not checked by the kernel read path (scrub only; unobserved).

## check: logged attribute intents on recovery
ATTRI intents (XFS_ATTRI_OP_FLAGS_SET, REMOVE, REPLACE, PPTR_*) in the log are redone on recovery, so a mount without `norecovery` (also `ro`) may rewrite attr forks (linux:fs/xfs/libxfs/xfs_log_format.h:1033 XFS_ATTRI_OP_FLAGS_SET). Validation of the intent's name and value at recovery, and the outcome of a failure (mount refused versus intent dropped): unobserved; see reader-kernel-log.

## check: sick marking and mount-level result
Every -EFSCORRUPTED above on the attr fork marks the inode sick and logs a corruption message; the mount stays up and the rest of the volume stays readable. No attr check runs at mount. Exception: inodes read at mount (root, metadata inodes) with a bad forkoff or attr fork refuse the mount through the inode read failure; which of them carry attr forks: unobserved.
