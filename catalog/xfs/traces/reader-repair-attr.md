# Trace: xfs_repair as checker of attributes and parent pointers (xfsprogs-dev v7.3.0)

Forms given here by their words and not by a number were cases until 2026-12-27; [reduced.tsv](../reduced.tsv) has the case that stays for each.

Source: `xfsprogs-dev:repair/`. Pointer form `file:line symbol`. "-n" = `no_modify` set; "default" = repair mode. Messages go through `do_warn` (the run goes on) unless noted. The exit status from the findings is `unobserved` here (rules section 3 gives the mapping). Checker only; the kernel's attr reader is `reader-kernel-attr`. Checks in `libxfs` that repair calls (`libxfs_attr_namecheck`, `libxfs_attr_check_namespace`, `libxfs_attr_shortform_verify`, `libxfs_attr_hashval`, and the buffer verifiers `xfs_attr3_leaf_buf_ops`, `xfs_da3_node_buf_ops`, `xfs_attr3_rmt_buf_ops`) are the kernel's code (`libxfs/xfs_attr.c:1614 xfs_attr_check_namespace`, `libxfs/xfs_attr.c:1621 xfs_attr_namecheck`, `libxfs/xfs_attr_leaf.c:1153 xfs_attr_shortform_verify`); their per-field conditions are in the kernel trace.

## flow: where attribute forks are checked
- `dinode.c:2756` (phase 3 only, `extra_attr_check`) calls `attr_repair.c:1329 process_attributes`. It picks the form by `di_aformat`: LOCAL -> `process_shortform_attr` (`attr_repair.c:1342`); EXTENTS or BTREE -> `process_longform_attr` (`attr_repair.c:1346`); anything else prints `illegal attribute format %d, ino %llu` and returns 1 (`attr_repair.c:1352`).
- Return 1 with `repair == 0` prints `problem with attribute contents in inode %llu`, then default: `clear_dinode_attr` (`dinode.c:2763`); -n: `would clear attr fork` (`dinode.c:2765`). Return 1 with `repair != 0` only marks the inode dirty (`dinode.c:2771`).
- `dinode.c:103 clear_dinode_attr` prints `clearing inode %llu attributes` (default) or `would have cleared inode %llu attributes` (-n) to stderr (`dinode.c:110-115`). Default: zeroes `di_anextents`, sets `di_aformat` to EXTENTS, sets the sf `totsize` to the header size and `count` to 0, and sets `di_forkoff` to 0 (`dinode.c:117-149`). -n returns before changing anything.
- Earlier, in phase 3 (`dinode.c:2675-2718`), a failure of the fork's own mapping checks prints `bad attribute fork in inode %llu`; default then tries `rebuild_bmap` once (`rebuilding inode %llu attr fork`) and on failure prints `, clearing attr fork` and calls `clear_dinode_attr`; -n prints `would have tried to rebuild inode %llu attr fork or cleared it` (`dinode.c:2705`) or `, would clear attr fork` (`dinode.c:2710`). The fork-level extent checks belong to the inode trace; `unobserved` here.
- Design note (`attr_repair.c:94-122`): any bad leaf or node block makes repair clear the whole attr fork; only shortform entries are removed one by one.

## check: shortform count 0 with totsize wrong
- Condition: `hdr->count == 0` and `totsize != sizeof(xfs_attr_sf_hdr)` (`attr_repair.c:224-226`).
- -n: `would junk the attribute fork since count is 0 for inode %llu`, returns 1 with repair 0, so the caller prints `problem with attribute contents` and `would clear attr fork` (`attr_repair.c:236-241`).
- default: `there are no attributes in the fork for inode %llu`, sets totsize to the header size, `repair = 1`, returns 1 (`attr_repair.c:228-235`); the fork is kept.

## check: shortform entry zero-length name
- Condition: `currententry->namelen == 0` (`attr_repair.c:257`). Prints `zero length name entry in attribute fork,` then default ` truncating attributes for inode %llu to %d` (`repair = 1`, loop ends) or -n ` would truncate attributes for inode %llu to %d` (`attr_repair.c:258-268`). Entries from index i on are dropped by the count and totsize fix-ups below.

## check: shortform name or value lengths exceed totsize
- Condition: `remainingspace < namelen` or `remainingspace - namelen < valuelen` (`attr_repair.c:274-276`). Prints `name or value attribute lengths are too large,` then truncate (default) or would truncate (-n) as above (`attr_repair.c:277-291`). A zero `valuelen` is allowed (`attr_repair.c:270`). The loop also stops silently when `currentsize + sizeof(xfs_attr_sf_entry) - 1 > totsize` (`attr_repair.c:252-254`); the count fix-up then applies.

## check: shortform entry flags
- Per-entry checks that set `junkit` (`attr_repair.c:294-335`):
  - flags outside `XFS_ATTR_ONDISK_MASK`: `unknown flags 0x%x in shortform attribute %d in inode %llu` (`attr_repair.c:294`; the mask is ROOT, SECURE, PARENT, LOCAL, INCOMPLETE, `libxfs/xfs_da_format.h:732 XFS_ATTR_ONDISK_MASK`);
  - more than one namespace bit: `multiple namespaces for shortform attribute %d in inode %llu` (`attr_repair.c:301`);
  - name fails `libxfs_attr_namecheck`: `entry contains illegal character in shortform attribute name` (`attr_repair.c:309`);
  - `XFS_ATTR_INCOMPLETE` set: `entry has INCOMPLETE flag on in shortform attribute` (`attr_repair.c:317`);
  - `XFS_ATTR_PARENT` set on a filesystem without the parent feature: `parent pointer found on filesystem that doesn't support parent pointers` (`attr_repair.c:330`).
- Action (`attr_repair.c:340-359`): default `removing attribute entry %d for inode %llu`, the entry is memmoved out, `count--`, `repair = 1`; -n `would remove attribute entry %d for inode %llu`.

## check: shortform root security values (ACL, MAC, capability)
- Only for entries with `XFS_ATTR_ROOT` (`attr_repair.c:324`), through `valuecheck` (`attr_repair.c:131`): name `SGI_ACL_FILE` or `SGI_ACL_DEFAULT` with a value failing `xfs_acl_valid` (`attr_repair.c:1364`; `Too many ACL entries, count %d` at `attr_repair.c:1295`); name prefix `SGI_MAC_FILE` with a value failing `xfs_mac_valid` (`attr_repair.c:1450`); name prefix `SGI_CAP_FILE` with `valuelen != sizeof(xfs_cap_set_t)`. Each prints `entry contains illegal value in attribute named ...` (`attr_repair.c:158`, `attr_repair.c:184`, `attr_repair.c:190`) and sets `junkit`. These names are IRIX-era and Linux does not write them, so a case needs a field edit. The value layouts `xfs_acl_valid` and `xfs_mac_valid` test are `unobserved` (not read).

## check: shortform count and totsize fix-up
- After the loop: `hdr->count != i` -> default `corrected attribute entry count in inode %llu, was %d, now %d`, count set to i, `repair = 1`; -n `would have corrected attribute entry count in inode %llu from %d to %d` (`attr_repair.c:368-380`). `totsize != currentsize` -> default `corrected attribute entry totsize in inode %llu, was %d, now %d`; -n `would have corrected attribute totsize in inode %llu from %d to %d` (`attr_repair.c:383-397`).
- Final gate: `libxfs_attr_shortform_verify` failure -> default `inode %llu shortform attr verifier failure, cleared attrs` with count 0, totsize the header size, `repair = 1`; -n `inode %llu shortform attr verifier failure, would have cleared attrs` (`attr_repair.c:399-413`).
- The return value is `*repair`. With -n `repair` stays 0, so a shortform problem that was only "would have" fixed returns 0 and no `problem with attribute contents` line follows (the count-0 branch above returns 1 directly).

## check: attr fork block 0 missing or unreadable
- `process_longform_attr` (`attr_repair.c:1189`): `blkmap_get(blkmap, 0)` is NULL: if `di_aformat == EXTENTS` and `di_anextents == 0` the fork is accepted silently (`attr_repair.c:1205-1207`, "the kernel can handle this state"); otherwise `block 0 of inode %llu attribute fork is missing`, return 1 (`attr_repair.c:1208-1211`).
- Block 0 fails `libxfs_verify_fsbno`: `block in attribute fork of inode %llu is not valid`, return 1 (`attr_repair.c:1215-1218`).
- `libxfs_buf_read` error: `can't read block 0 of inode %llu attribute fork`, return 1 (`attr_repair.c:1225`). The read uses `xfs_da3_node_buf_ops` and `LIBXFS_READBUF_SALVAGE`, so a verifier failure arrives as `b_error`, not as a read error.
- `b_error == -EFSCORRUPTED`: `corrupt block 0 of inode %llu attribute fork`, return 1 (`attr_repair.c:1231-1237`). `-EFSBADCRC`: `bad checksum for block 0 in attribute fork for inode %llu`, `repair++`; the block is kept and rewritten in default mode only (`attr_repair.c:1239-1244`, mark_dirty at `attr_repair.c:1126` and `attr_repair.c:1168`).

## check: attr block 0 owner, blkno and uuid (v5)
- `__check_attr_header` (`attr_repair.c:1042`), only for magic `XFS_ATTR3_LEAF_MAGIC` or `XFS_DA3_NODE_MAGIC` (`attr_repair.c:1049`):
  - `expected owner inode %llu, got %llu, attr block %llu` (`attr_repair.c:1054`);
  - `expected block %llu, got %llu, inode %llu attr block` (`attr_repair.c:1062`);
  - `wrong FS UUID, inode %llu attr block %llu` (`attr_repair.c:1070`, compared with `sb_meta_uuid`).
- Each returns 1 with `repair = 0`, and the fork is cleared. This runs on block 0 only; later leaf blocks get only the buffer verifier.

## check: attr block 0 bad magic
- Magic other than leaf (0xfbee, 0x3bee) or da node (0xfebe, 0x3ebe): `bad attribute leaf magic # %#x for dir ino %llu`, return 1 (`attr_repair.c:1259-1274`). The text says "dir ino" but this is the attr path.

## check: sibling pointers in block 0
- Leaf root (`process_longform_leaf_root`, `attr_repair.c:1081`) and node root (`process_longform_da_root`, `attr_repair.c:1134`): `forw != 0 || back != 0` -> default `clearing forw/back pointers in block 0 for attributes in inode %llu` (both set to 0, block rewritten); -n `would clear forw/back pointers in block 0 for attributes in inode %llu` (`attr_repair.c:1099-1113`, `attr_repair.c:1151-1165`). The fork is kept.

## check: leaf block empty at block 0
- `process_leaf_attr_block` (`attr_repair.c:638`): `!leafhdr.count && da_bno == 0` (`attr_repair.c:664`). -n: `do_log` `would clear empty leaf attr block 0, inode %llu`, returns 0 (the fork is not judged bad). default: `will clear empty leaf attr block 0, inode %llu`, returns 1, so the fork is cleared (`attr_repair.c:672-675`). The kernel verifier tolerates this state (comment `attr_repair.c:658-663`).

## check: leaf count out of range
- `!leafhdr.count` (blocks other than 0) or `count * sizeof(xfs_attr_leaf_entry) + header size > blocksize`: `bad attribute count %d in attr block %u, inode %llu`, return 1 (`attr_repair.c:679-686`). The header size comes from `xfs_attr3_leaf_hdr_size` (`attr_repair.c:656`).

## check: leaf entry nameidx past block
- `nameidx > sb_blocksize`: `bad attribute nameidx %d in attr block %u, inode %llu`, `clearit` (`attr_repair.c:696-702`). `nameidx == blocksize` passes this test; whether the entry body fits is decided by the used-space map below.

## check: leaf entry flags
- Flags outside `XFS_ATTR_ONDISK_MASK`: `unknown flags 0x%x in attribute entry #%d in attr block %u, inode %llu`, `clearit` (`attr_repair.c:704-710`). More than one namespace bit (`libxfs_attr_check_namespace`): `multiple namespaces for attribute entry %d in attr block %u, inode %llu`, `clearit` (`attr_repair.c:712-718`).

## check: leaf entry INCOMPLETE
- `XFS_ATTR_INCOMPLETE` on a leaf entry only logs (`do_log`) `attribute entry #%d in attr block %u, inode %llu is INCOMPLETE` and does not clear the fork (`attr_repair.c:720-730`), to keep security labels. For a remote INCOMPLETE entry the value is not read (`attr_repair.c:602-603`) and `valueblk == 0` is accepted (`attr_repair.c:581-582`).
- This differs from shortform, where INCOMPLETE removes the entry (`attr_repair.c:317`). A catalog line saying that repair removes an INCOMPLETE leaf entry (XFS-VAL-XATTR-011) is true for shortform only; for a leaf entry repair keeps it.

## check: leaf entry overlaps the used-space map
- A one-bit-per-byte map is seeded with `[0, header size)` (`attr_repair.c:688-689`). Each entry's slot `[start, start + sizeof(xfs_attr_leaf_entry))` is claimed first (`attr_repair.c:733-741`): a conflict prints `attribute entry %d in attr block %u, inode %llu claims already used space`, `clearit`. The body `[nameidx, nameidx + thissize)` is claimed after the name and hash checks (`attr_repair.c:757-764`): `attribute entry %d in attr block %u, inode %llu claims used space`, `clearit`.
- `set_da_freemap` warns first (`attr_repair.c:53-72`): `bad range claimed [%d, %d) in da block` (start > stop), `byte range end [%d %d) in da block larger than blocksize %d`, or `multiply claimed byte %d in da block`. A body running past the block end gives the `byte range end` warning plus `claims used space`.

## check: local entry name
- `process_leaf_attr_local` (`attr_repair.c:486`): `namelen == 0` or `libxfs_attr_namecheck` fails: `attribute entry %d in attr block %u, inode %llu has bad name (namelen = %d)`, return -1 which sets `clearit` (`attr_repair.c:499-506`).

## check: local entry hashval
- The hash is recomputed with `libxfs_attr_hashval(flags, name, namelen, value, valuelen)`; `entry->hashval != computed` or `hashval < last_hashval`: `bad hashvalue for attribute entry %d in attr block %u, inode %llu`, return -1 (`attr_repair.c:516-526`). `last_hashval` is the previous entry's hashval in the block, and across leaf blocks the greatest hashval of the previous block (`attr_repair.c:948`, passed at `attr_repair.c:911`). Entries out of hash order are therefore a repair finding (the fork is cleared).

## check: local entry root security value and parent flag
- `XFS_ATTR_ROOT`: `valuecheck` failure: `bad security value for attribute entry %d in attr block %u, inode %llu`, return -1 (`attr_repair.c:529-537`). `XFS_ATTR_PARENT` without the parent feature: `parent pointer found in attribute entry %d in attr block %u, inode %llu on filesystem that doesn't support parent pointers`, return -1 (`attr_repair.c:539-545`).
- A local entry whose body runs past the block is caught by the body claim `[nameidx, nameidx + entsize)` (`xfs_attr_leaf_entsize_local`, `attr_repair.c:547`), not by a value check.

## check: remote entry consistency
- `process_leaf_attr_remote` (`attr_repair.c:552`): `namelen == 0`, name check failure, hash mismatch or order violation: `inconsistent remote attribute entry %d in attr block %u, ino %llu`, return -1 (`attr_repair.c:568-579`). A non-INCOMPLETE entry with `valueblk == 0` gets the same message (`attr_repair.c:581-586`).
- `XFS_ATTR_PARENT` on a remote entry: without the feature `parent pointer found in attribute entry ... on filesystem that doesn't support parent pointers`; with the feature `parent pointer found in attribute entry ... with bogus remote value` (`attr_repair.c:588-600`); return -1 either way, so a parent pointer stored remote clears the whole fork.

## check: remote value blocks
- For a non-INCOMPLETE remote entry, `rmtval_get` (`attr_repair.c:424`) reads `valuelen` bytes block by block from file block `valueblk` through the attr-fork `blkmap`. Block missing (hole): `remote block for attributes of inode %llu is missing`; read failure: `can't read remote block for attributes of inode %llu`; `b_error` EFSBADCRC or EFSCORRUPTED from `xfs_attr3_rmt_buf_ops`: `Corrupt remote block for attributes of inode %llu` (`attr_repair.c:441-463`). Each sets `clearit`; the caller prints `remote attribute get failed for entry %d, inode %llu` and returns -1 (`attr_repair.c:613-619`). A v4 filesystem has no per-block header (`hdrsize = 0`, `attr_repair.c:433`).
- A root remote value then goes through `valuecheck`; failure: `remote attribute value check failed for entry %d, inode %llu`, return -1 (`attr_repair.c:620-627`). Allocation failure: `cannot malloc enough for remotevalue attribute for inode %llu` and `SKIPPING this remote attribute`, the entry is accepted (`attr_repair.c:605-612`).
- Remote value blocks are not cross-checked for double use here (comment `attr_repair.c:112-116`); that belongs to the fork-level mapping checks.

## check: leaf header firstused and usedbytes
- Only when no entry set `clearit` (`attr_repair.c:771`). `(holes == 0 && firstb != firstused) || firstused > firstb`: default `- resetting first used heap value from %d to %d in block %u of attribute fork of inode %llu`, `repair = 1`; -n `- would reset first used value from %d to %d in block %u of attribute fork of inode %llu` (`attr_repair.c:779-797`). `usedbs != usedbytes`: default `- resetting usedbytes cnt from %d to %d in block %u of attribute fork of inode %llu`; -n `- would reset usedbytes cnt from %d to %d in block %u of attribute fork of %llu` (`attr_repair.c:799-815`).
- `firstb` starts at the block size and is the minimum `nameidx` over the entries; `usedbs` sums the entry body sizes only. The header is rewritten only when `*repair` is set (`attr_repair.c:831`). The fork is kept. The `holes` flag and the freemap array are not checked (`attr_repair.c:817-822`).

## check: node-form attr tree (traverse_int_dablock)
- Entered from `process_longform_da_root` after block 0 is released (`attr_repair.c:1173`, `attr_repair.c:1001 process_node_attr`). A 0 return from `da_util.c:83 traverse_int_dablock` (called with `XFS_ATTR_FORK`, geometry `m_attr_geo`, starting at dablk 0) makes `process_node_attr` return 1 (`attr_repair.c:1027-1029`), and the fork is cleared.
- Warnings (`FORKNAME` gives `attr` for the attr fork; the macro is outside the files read, `unobserved`): `can't read attr block %u for inode %llu` (`da_util.c:131`); `corrupt attr tree block %u for inode %llu` (verifier EFSBADCRC or EFSCORRUPTED, `da_util.c:138-144`); `bad attr magic number 0x%x in inode %llu bno = %u` (`da_util.c:164`); `bad attr record count in inode %llu, count = %d, max = %d` (count > `node_ents`, `da_util.c:172`); `bad header depth for directory inode %llu` (root level < 1 or >= `XFS_DA_NODE_MAXDEPTH`, `da_util.c:186`; the text says directory even for attrs); `bad attr btree for inode %llu` (a child level is not parent level - 1, `da_util.c:198`). A block that cannot be mapped (`blkmap_getn` returns 0) fails silently (`da_util.c:123`). The walk follows `btree[0].before` down the left edge (`da_util.c:215`).

## check: node-form leaf level walk
- `attr_repair.c:843 process_leaf_attr_level`:
  - leaf bno 0: `btree cycle detected in attribute fork for inode %llu` (`attr_repair.c:864`);
  - `blkmap_get` NULL: `can't map block %u for attribute fork for inode %llu` (`attr_repair.c:877`);
  - read error: `can't read file block %u (fsbno %llu) for attribute fork of inode %llu` (`attr_repair.c:888`);
  - leaf magic not 0xfbee or 0x3bee: `bad attribute leaf magic %#x for inode %llu` (`attr_repair.c:900`);
  - `process_leaf_attr_block` nonzero: fork cleared (`attr_repair.c:911`);
  - `leafhdr.back != prev_bno`: `bad sibling back pointer for block %u in attribute fork for inode %llu` (`attr_repair.c:930`).
  All of these go to `error_out`, return 1, and the fork is cleared.
- A loop or out-of-range pointer in the `forw` chain has no direct test: `forw` is followed until 0. A `forw` that points back to an earlier block fails the `back != prev_bno` test (`attr_repair.c:930`) or the hash-order test; a `forw` beyond the fork fails `blkmap_get` (`attr_repair.c:877`). Whether every cycle ends the walk is `unobserved`.
- The leaf level is read with `xfs_attr3_leaf_buf_ops` and a salvage read, so a verifier failure on a later leaf shows as the `can't read` warning or as the CRC fix below; which of the two is `unobserved` (the salvage flag's effect on `b_error` is in libxfs).
- Bad checksum on a leaf block that otherwise passes: `bad checksum for block %u in attribute fork for inode %llu`; default marks the block dirty (rewritten with a new CRC), -n only reports (`attr_repair.c:953-964`). The block number printed is `da_bno` after it was advanced to `forw` (`attr_repair.c:939`, `attr_repair.c:954`), so it names the next block, not the bad one.

## check: node path verification between leaves
- `da_util.c:474 verify_da_path` (called when `forw != 0`, `attr_repair.c:942`): a level with no buffer returns 1 silently (`da_util.c:499`); a node with `count == 0` returns 1 silently (`da_util.c:511`). When the parent's entries are used up it reads the next interior block through `forw`: `can't get map info for attr block %u of inode %llu` (`da_util.c:549`), `can't read attr block %u for inode %llu` (`da_util.c:560`), `corrupt attr tree block %u for inode %llu` (`da_util.c:566`), then `bad magic number %x in attr block %u for inode %llu`, `bad back pointer in attr block %u for inode %llu`, `entry count %d too large in attr block %u for inode %llu`, `bad level %d in attr block %u for inode %llu` (`da_util.c:583-608`). Any of them returns 1 and the fork is cleared. A parent entry whose `before` differs from the child bno returns 1 silently (`da_util.c:655-667`).
- Hash mismatch between parent entry and child: default `correcting bad hashval in interior attr block\n\tin (level %d) in inode %llu.`, the entry hashval is rewritten and the block marked dirty; -n `would correct bad hashval in interior attr block ...` (`da_util.c:672-688`). The fork is kept. An interior block with a bad CRC: `bad checksum in attr tree block %u for inode %llu`; default rewrites it (`da_util.c:628-634`).
- `da_util.c:293 verify_final_da_path` (called after the last leaf, `attr_repair.c:969`) checks the right edge, one level at a time: `attr block used/count inconsistency - %d/%hu` (entry index != count - 1, `da_util.c:325`); `attr block hashvalue inconsistency, expected > %u / saw %u` (`da_util.c:335`); `bad attr forward block pointer, expected 0, saw %u` (`da_util.c:343`); then `bad attr block in inode %llu` (`da_util.c:349`). Any of them, or a `before` mismatch (silent, `da_util.c:363-375`), makes the caller print `bad hash path in attribute fork for inode %llu` and the fork is cleared (`attr_repair.c:973`). A hashval mismatch on the right edge is corrected: `correcting bad hashval in non-leaf attr block\n\tin (level %d) in inode %llu.` default, `would correct bad hashval in non-leaf attr block ...` -n (`da_util.c:379-392`).
- Node root `forw`/`back` clearing: see "sibling pointers in block 0".

## check: parent pointers, where the check runs
- Phase 6 (`phase6.c:3737`) calls `pptr.c:1321 check_parent_ptrs` after directory processing. It returns at once unless the filesystem has the PARENT incompat feature (`xfs_has_parent`, `pptr.c:1327`). Each AG is one work item (`check_ag_parent_ptrs`, `pptr.c:1247`) that walks every inode the incore map calls in use (`pptr.c:1291`), loads it with `libxfs_iget` and checks it (`pptr.c:1296-1310`). Load failure: default `do_error` (fatal) `loading ino %llu for parent pointer check failed: %s`; -n a `do_warn` of the same text and the inode is skipped (`pptr.c:1297-1308`).
- The expected set (the "master list") is built by directory processing: `phase6.c:2958` (through `dir_hash_add_parent_ptrs`, `phase6.c:3144`) and the orphanage and lost+found links (`phase6.c:907`, `phase6.c:1204`) call `pptr.c:362 add_parent_ptr` for each dirent. A dirent repaired or removed in phase 6 therefore changes what the pointers are compared against.
- Metadata inodes: `phase6.c:3531` calls `pptr.c:1385 try_erase_parent_ptrs` before linking a quota metadata inode, because metadata files must not carry parent pointers. -n: `would delete garbage parent pointers in metadata ino %llu` (`pptr.c:1399-1403`); default: every ATTR_PARENT xattr is queued by `erase_pptrs` and removed by `remove_garbage_xattrs` (`pptr.c:1406-1429`), with no warning line of its own. Returns at once when `xfs_has_parent` is false.

## check: parent pointer xattr that does not decode
- `check_file_parent_ptrs` (`pptr.c:1205`) walks the file's attrs with `xattr_walk` (`examine_xattr`, `pptr.c:595`). Only entries with `XFS_ATTR_PARENT` are looked at (`pptr.c:616`). `libxfs_parent_from_attr` failing (name or value is not a valid pointer; the conditions are in `libxfs/xfs_parent.c`, see the kernel trace) goes to `record_garbage_xattr` (`pptr.c:656-659`).
- -n: `would delete garbage parent pointer extended attributes in ino %llu`, printed once per inode (`pptr.c:514-521`). default: `deleting garbage parent pointer extended attributes in ino %llu` once per inode; the offending attributes are queued and removed with `libxfs_attr_set(... REMOVE)` after the walk (`pptr.c:523-565`, `pptr.c:420-492`, called at `pptr.c:1235`).
- Walk failure: default `do_error` (fatal) `ino %llu parent pointer scan failed: %s`; -n a warning of the same text and the inode is skipped (`pptr.c:1224-1233`).

## check: file has pointers but no dirent refers to it
- In `crosscheck_file_parent_ptrs` (`pptr.c:1046`): the master list has no entry for this inode (`!ag_pptr || child_agino > agino`) and the file has pointers (`nr_file_pptrs > 0`): `clear_all_pptrs`. -n `would delete unlinked ino %llu parent pointers`; default `deleting unlinked ino %llu parent pointers` and every pointer is removed (`pptr.c:1059-1070`, `pptr.c:717-764`). An inode moved to lost+found gets a master entry first (`phase6.c:1204`), so it is matched, not wiped.
- Master list behind the inode (`child_agino < agino`): fatal `do_error` `found dirent referring to ino %llu even though inobt scan moved on to ino %llu?!` (`pptr.c:1072-1086`); an internal inconsistency, `unobserved` how to build it.

## check: pointer missing, extra or stale (the comparison)
- Both lists are sorted by (parent_ino, namehash, name cookie) (`cmp_file_to_ag_pptr`, `pptr.c:976-1011`). A pointer whose name is not in the global name list always sorts lower. The merge (`pptr.c:1101-1182`) then does:
  - dirent without pointer: -n `would add missing ino %llu parent pointer (ino %llu gen 0x%x name '%.*s')`; default `adding missing ino ...` and `libxfs_parent_set` (`pptr.c:768-816`);
  - pointer without dirent: -n `would remove bad ino %llu parent pointer (ino %llu gen 0x%x name '%.*s')`; default `removing bad ino ...` and `libxfs_parent_unset` (`pptr.c:820-867`); pointers left after the master list is used up get the same treatment (`pptr.c:1184-1200`);
  - same parent ino, hash and name but different `parent_gen`, name length, hash or bytes: -n `would update ino %llu parent pointer (ino %llu gen 0x%x name '%.*s') -> (ino %llu gen 0x%x name '%.*s')`; default `updating ...`, which removes the old pointer and adds the right one, ignoring EEXIST (`pptr.c:874-973`);
  - a dirent seen twice because `..` was reprocessed (`AG_PPTR_POSSIBLE_DUP`: same parent, gen, name and child) is added once (`crosscheck_want_skip_dup`, `pptr.c:1020-1035`).
- A link-count mismatch (XFS-INV-PPTR-003) is not tested in `pptr.c`; the pointers are compared with dirents, and the link count is repaired by the nlink pass (`unobserved`, not read in this unit).
- Directory-side `..` handling belongs to `reader-repair-dir`.

## check: parent pointer on a filesystem without the feature
- Shortform: the entry is removed (see "shortform entry flags"). Leaf local or remote entry: the whole fork is cleared (see the leaf checks). `check_parent_ptrs` itself does nothing (`pptr.c:1327`).
- No code in `pptr.c`, `attr_repair.c` or `da_util.c` sets `XFS_SB_FEAT_INCOMPAT_PARENT`; whether another part of xfs_repair upgrades a filesystem to add pointers (the form "volume with the parent pointer feature bit") is `unobserved` in this unit.

## check: parent pointer name length
- The xattr name is the dirent name and the value is a fixed `xfs_parent_rec` (`pptr.c:619 libxfs_parent_from_attr`). Repair has no length check of its own for pointers; a 255-byte or 1-byte name is accepted or refused by `libxfs_parent_from_attr` and the leaf `libxfs_attr_namecheck` (`attr_repair.c:309`, `attr_repair.c:500`). The exact limits are `unobserved` here; see the kernel trace (`libxfs/xfs_parent.c`).
