# Reader trace: linux-exfat-reader (v7.3) and relan (v1.4.0), the root's primary entries

Sources: `linux:fs/exfat/` and `linux:fs/nls/nls_base.c` at v7.3; `exfat:libexfat/` and `exfat:fuse/main.c` at v1.4.0; `exfat-spec`.
Read from code only; nothing was run. Mount order: root chain count, up-case table, bitmap, root's first bit, used-cluster count
(`linux:fs/exfat/super.c:619 __exfat_fill_super`). Entry type classes are in `linux-exfat-reader-set.md`, "check: entry type
classes"; the root chain, statfs and the root inode are in `linux-exfat-reader-boot.md`. `errors=` default (remount read-only) is in
the set trace, "Defaults and switches".

## check: scan for the bitmap and up-case entries (EXFAT-VAL-DIR-011, EXFAT-VAL-DIR-012, EXFAT-VAL-DIR-013, EXFAT-INV-UPCASE-007, EXFAT-VAL-UPCASE-014, an unknown invariant, an unknown invariant, an unknown invariant, an unknown invariant, EXFAT-INV-BITMAP-003, EXFAT-VAL-BITMAP-006)

- Each scan is separate, goes slot by slot along the root's FAT chain and matches the type byte alone, so **order does not matter**:
  entries after file sets, deleted slots or in a later cluster are found. Deleted slots (`01h`, `02h`) and every other type are passed
  over. `linux:fs/exfat/nls.c:738 exfat_create_upcase_table`, `linux:fs/exfat/balloc.c:131 exfat_load_bitmap`
- **Up-case:** the first `82h` wins; later ones are never read, also when the first one is bad (the default table is used instead).
  `linux:fs/exfat/nls.c:738 exfat_create_upcase_table`
- **Up-case and `00h`:** the `break` on `00h` leaves only the loop over the current cluster; the scan then goes on with the next
  cluster of the root chain. An `82h` after a `00h` in the same cluster is not found; one at the start of the region of a later cluster,
  before any `00h` there, **is**. This narrows "before the first 00h entry" in the boot trace. `linux:fs/exfat/nls.c:738`
- **Bitmap:** the first `81h` whose BitmapFlags byte is exactly `00h` wins. A first entry with `01h`, or with a reserved bit (`02h`), is
  passed over; with no other, the mount fails `-EINVAL` "failed to load alloc-bitmap". A second entry with flags `00h` is ignored. The
  scan stops at `00h` with `-EINVAL`. `linux:fs/exfat/balloc.c:131 exfat_load_bitmap`
- The specification says reserved fields are not to be relied on; refusing BitmapFlags `02h` is Linux's own behaviour
  (`exfat-spec` section 7.1.2; `linux:fs/exfat/balloc.c:131`).
- **Missing up-case entry:** `exfat_fs_error` "no upcase table entry" (read-only by default), default table, mount goes on.
  **Missing bitmap:** mount fails. `linux:fs/exfat/nls.c:738`, `linux:fs/exfat/balloc.c:131`
- SecondaryCount, SetChecksum and reserved bytes of these entries are not read. An unreadable root sector or bad link gives `-EIO`.

## check: allocation bitmap load (EXFAT-VAL-BITMAP-003, EXFAT-VAL-BITMAP-004, EXFAT-VAL-BITMAP-005, EXFAT-INV-BITMAP-001, EXFAT-GRD-BITMAP-007, an unknown invariant)

- Size, contiguous reading from any FirstCluster and the test of the bitmap's own bits: see `linux-exfat-reader-boot.md`, "check:
  allocation bitmap entry at mount". `linux:fs/exfat/balloc.c:86 exfat_allocate_bitmap`
- Bit use, free counts and chain cases belong to the alloc reader trace.

## check: up-case table load, size and checksum (EXFAT-CHK-UPCASE-008, EXFAT-GRD-UPCASE-012, EXFAT-GRD-UPCASE-013, EXFAT-GRD-UPCASE-015, EXFAT-VAL-UPCASE-003, EXFAT-VAL-UPCASE-004)

`linux:fs/exfat/nls.c:647 exfat_load_upcase_table`, `:738 exfat_create_upcase_table`.

- DataLength only sets the number of sectors read: `ceil(DataLength / sector size)`, contiguous from FirstCluster. The FAT is not read,
  so a **fragmented chain** is read as the sectors that happen to follow; the checksum then fails and the default table is used.
- Words are processed until the index passes FFFFh, **not** until DataLength. TableChecksum is computed over exactly the bytes
  processed, including any bytes after DataLength in the last sector. No even/odd test exists: an odd DataLength that needs the same
  sectors changes nothing.
- Accepted when index >= FFFFh and the checksum matches. Otherwise an error message only (no fs error, mount stays read-write) and the
  default table.
- A table that reaches exactly index FFFFh and no further (one word short) processes one more word from the sector, which enters the
  checksum; so such a table is accepted only if TableChecksum covers that word too (or the table ends on a sector boundary).
- Wrong TableChecksum: default table.
- **DataLength longer than the words needed** (EXFAT-VAL-UPCASE-003): extra words are read but not summed. A TableChecksum over all DataLength
  bytes therefore mismatches (default table); one over only the consumed bytes is accepted. The specification defines TableChecksum
  over DataLength bytes, so Linux differs. `exfat-spec` section 7.2 (Up-case Table Directory Entry)
- **DataLength 0:** `exfat_fs_error` "bad upcase table size", default table, mount goes on read-only by default.
- **DataLength far too large** (e.g. 2^40): the loop keeps reading sectors to the end of the count; the first read past the device
  fails, `-EIO`, **mount fails**. A moderately large one that stays on the device behaves as EXFAT-VAL-UPCASE-003.
- **FirstCluster 0 or 1:** `clus - 2` wraps as unsigned, the sector is far outside the device, the read fails: mount fails `-EIO`
  (`linux:fs/exfat/exfat_fs.h:380 exfat_cluster_to_sector`). FirstCluster past the heap: `-EIO` if past the device, else the bytes there
  are read, the checksum fails and the default table is used. No range test exists.

## check: up-case compressed runs and odd forms (EXFAT-VAL-UPCASE-001, EXFAT-VAL-UPCASE-002, EXFAT-VAL-NAME-005, EXFAT-VAL-UPCASE-009, EXFAT-GRD-UPCASE-010, EXFAT-VAL-UPCASE-011)

`linux:fs/exfat/nls.c:647 exfat_load_upcase_table`.

- Per word, in this order: after a marker, it is a count added to the index; else a word equal to the index is identity; else `FFFFh`
  is a marker; else it is the mapping. So a literal `FFFFh` at index FFFFh is identity, and the 128 KiB uncompressed form (EXFAT-VAL-UPCASE-002)
  and FatFs's partly packed form (EXFAT-VAL-NAME-005) load like the recommended one.
- A table cut short (e.g. 128 words): the sector's remaining bytes are processed as words; unless what follows on disk completes the
  table and TableChecksum covers it, index stays short or the checksum differs: default table.
- A run past FFFFh ends processing; index >= FFFFh, so it is accepted if the checksum matches. A final `FFFFh` marker takes the next
  word in the sector as its count (summed).
- The first 128 mappings are not checked: a different mapping with a matching checksum is used. `linux:fs/exfat/nls.c:452 exfat_toupper`
- A stored mapping of `0000h` means identity. `linux:fs/exfat/nls.c:452`

## check: fallback table and what changes for look-up (EXFAT-CHK-UPCASE-008, EXFAT-VAL-UPCASE-009, EXFAT-INV-UPCASE-007)

- The default is `uni_def_upcase`, 2918 words (5836 bytes, the length of the recommended compressed table), decompressed the same way,
  without checksum. Whether its words equal the recommended table was not compared here. `linux:fs/exfat/nls.c:702 exfat_load_default_upcase_table`
- The whole volume table is replaced, never merged. Name hash and name compare then use the default
  (`linux:fs/exfat/nls.c:452 exfat_toupper`, `:517`). Listing is unaffected. A file whose NameHash was computed with a volume mapping
  that differs from the default for a character in its name is listed but not found; names that differ only under the volume table
  stay distinct. See the set trace, "check: lookup by hash, length and name".

## check: volume label (EXFAT-VAL-LABEL-003, EXFAT-VAL-LABEL-004, EXFAT-VAL-LABEL-005, EXFAT-VAL-LABEL-006, EXFAT-VAL-LABEL-007, EXFAT-VAL-LABEL-008, EXFAT-VAL-LABEL-009, EXFAT-DMG-LABEL-013, EXFAT-VAL-LABEL-011, EXFAT-VAL-LABEL-012, EXFAT-DMG-LABEL-013)

Entry choice, absent label and CharacterCount 0 or above 11: see `linux-exfat-reader-boot.md`, "check: volume label
(FS_IOC_GETFSLABEL)". `linux:fs/exfat/dir.c:1223 exfat_get_volume_label_dentry`, `:1290 exfat_read_volume_label`.

- The first `83h` before the first `00h` wins; a second is never read. Deleted `03h` slots are skipped even if they hold a name.
- A label only in a subdirectory is not looked for. The mount never reads the label, so no label state fails a mount.
- Only CharacterCount units are copied: stale units and reserved bytes after them are not returned (EXFAT-VAL-LABEL-005). Leading and trailing
  spaces are kept.
- CharacterCount 12..255 (EXFAT-DMG-LABEL-013, EXFAT-DMG-LABEL-013): the ioctl returns `-EIO`, without log or fs error. `linux:fs/exfat/dir.c:1290`
- Characters are not validated: `/ : * ?` and control codes are returned as stored; a `0000h` inside the count ends the string there.
  `linux:fs/nls/nls_base.c:189 utf16s_to_utf8s`, `linux:fs/exfat/nls.c:479 exfat_utf16_to_utf8`
- utf8 (default): a surrogate pair becomes one 4-byte sequence, a lone surrogate is dropped (`linux:fs/nls/nls_base.c:203-221`). Other
  `iocharset`: an unmapped character or a pair becomes `_` (`linux:fs/exfat/nls.c __exfat_utf16_to_nls`).

## check: volume GUID (EXFAT-VAL-LABEL-001, EXFAT-INV-GUID-001, EXFAT-CHK-ENTRY-008, EXFAT-INV-GUID-003, EXFAT-INV-GUID-004)

- `A0h` is classified `TYPE_GUID` and then never used: the value is not read, exposed or checked (null GUID, checksum, count and a second
  entry all have no effect). `linux:fs/exfat/dir.c:323 exfat_get_entry_type`; no other use of the type in `fs/exfat/`.
- A non-zero SecondaryCount does not reach over anything: every slot is judged by its own type byte, so following `81h`/`82h`/`83h`/`85h`
  entries are still used. `linux:fs/exfat/balloc.c:131`, `linux:fs/exfat/nls.c:738`
- Whether user-space identification tools report the GUID is outside these sources: `unobserved`.

## check: unknown benign and critical primaries (EXFAT-VAL-DIR-013, EXFAT-VAL-DIR-010, EXFAT-VAL-DIR-010, EXFAT-CHK-DIR-019)

- Root and subdirectory alike, Linux skips them in every scan, listing and lookup, whether benign (`A1h`, `A2h`, vendor) or critical
  (`84h`), without log or error; the mount succeeds. Their SecondaryCount is ignored and their secondary slots are skipped by type.
  See the set trace, "check: entry type classes". `linux:fs/exfat/dir.c:123-126`, `:1114-1123`
- The specification requires implementations to support all critical primaries of revision 1.00 and to record no others
  (`exfat-spec` section 6.3.1.2.1); Linux does not reject an unknown one.
- `81h`/`82h`/`83h` in a subdirectory are ignored.
- Deleting or renaming around them, and reuse of their slots, is the writer's side (not traced here).

## relan: scan of the root (EXFAT-VAL-DIR-011, EXFAT-VAL-DIR-012)

- One pass through `readdir` over the whole directory; size is the root's FAT chain counted at mount (a bad link or loop fails the mount).
  `exfat:libexfat/mount.c:36 rootdir_size`, `exfat:libexfat/node.c:387 readdir`, `:532 exfat_cache_directory`
- **`00h` does not end the scan:** a type without bit 7 is skipped like a deleted entry, so entries behind an end marker are used.
  `exfat:libexfat/node.c` (`default:` case of `readdir`)
- The mount fails `-EIO` if after the pass no up-case table or no bitmap was loaded. `exfat:libexfat/mount.c:323`

## relan: several or missing bitmap and up-case entries (EXFAT-INV-UPCASE-007, EXFAT-VAL-UPCASE-014, an unknown invariant, an unknown invariant, an unknown invariant, EXFAT-INV-BITMAP-003, EXFAT-VAL-BITMAP-006)

- Up-case: the first wins. Bitmap: **every `81h` reloads, so the last wins**; BitmapFlags is not read (identifier 1 or `02h` accepted).
  Either missing: mount fails; there is no default table. `exfat:libexfat/node.c:387 readdir`
- A bitmap entry in a subdirectory also replaces the loaded bitmap when that directory is read. Same code.
- Bitmap: invalid FirstCluster, or DataLength below ceil(ClusterCount / 8): `-EIO`. Read contiguously; its own bits are not tested.

## relan: up-case table load (EXFAT-VAL-UPCASE-001 to EXFAT-VAL-UPCASE-004, EXFAT-CHK-UPCASE-008 to EXFAT-GRD-UPCASE-013, EXFAT-GRD-UPCASE-015)

- FirstCluster outside 2..ClusterCount+1, or DataLength 0, odd, or above 131072: `-EIO`, mount fails. `exfat:libexfat/node.c:413`
- Reads exactly DataLength bytes contiguously (FAT not read). **TableChecksum is never verified.** `exfat:libexfat/node.c:440`
- The table starts as identity; `FFFFh` followed by a word is a run of that length, whatever the index; a final `FFFFh` is literal; words
  past 65536 entries are ignored. A short table therefore loads, the rest identity. `exfat:libexfat/node.c:363 decompress_upcase`
- A fragmented or garbage table loads as whatever bytes are there. First 128 mappings are not checked.
- Look-up compares, and hashes on write, through this table (`exfat:libexfat/lookup.c:61 compare_char`,
  `exfat:libexfat/utils.c:129 exfat_calc_name_hash`).

## relan: volume label (EXFAT-VAL-LABEL-003 to EXFAT-VAL-LABEL-008, EXFAT-VAL-LABEL-009, EXFAT-DMG-LABEL-013, EXFAT-VAL-LABEL-011, EXFAT-VAL-LABEL-012, EXFAT-DMG-LABEL-013)

- CharacterCount above **15**: `-EIO` for the directory, so in the root the mount fails. 12..15 are accepted. `exfat:libexfat/node.c:504`
- The count is otherwise ignored: all 15 units up to the first `0000h` are returned, so CharacterCount 0 or a short count with stale
  characters shows them. `exfat:libexfat/node.c:504`, `exfat:libexfat/utf.c exfat_utf16_to_utf8`
- The **last** `83h` wins (also one in a subdirectory read later); `03h` is skipped; none means an empty label. A lone high surrogate, or
  a high surrogate as unit 15, gives `-EIO`. `exfat:libexfat/utf.c utf16_to_wchar`
- Writing updates the **first** `83h`. `exfat:libexfat/node.c:1196 find_label`

## relan: volume GUID (EXFAT-VAL-LABEL-001, EXFAT-INV-GUID-001, EXFAT-CHK-ENTRY-008, EXFAT-INV-GUID-003, EXFAT-INV-GUID-004)

- There is **no case for `A0h`**: it is an "unknown entry type" and fails the directory with `-EIO`, so a volume made with
  `mkfs.exfat -U` or `tune.exfat -U` does not mount. The GUID's content never matters. `exfat:libexfat/node.c:519` (`default:`)
- With option `repair=` (ask or yes) the entry is instead marked deleted on disk (`20h`). The FUSE driver's default is no repair.
  `exfat:libexfat/repair.c exfat_fix_unknown_entry`, `exfat:libexfat/mount.c:77 parse_options`
- A deleted `20h` slot is skipped.

## relan: unknown benign and critical primaries (EXFAT-VAL-DIR-013, EXFAT-VAL-DIR-010, EXFAT-VAL-DIR-010, EXFAT-CHK-DIR-019)

- Every in-use type other than `81h`, `82h`, `83h`, `85h` is unknown, benign or critical alike (`84h`, `A1h`, `A2h`): `-EIO`. In the root
  the mount fails; in a subdirectory reading that directory fails and the rest of the volume works. `exfat:libexfat/node.c:519`,
  `:532 exfat_cache_directory`
- With `repair=`, the one slot is marked deleted; its secondaries are then unknown in turn and deleted one by one. Same pointers.

## Not covered here

File data and time stubs (EXFAT-FILE, TIME, INV-FILE, INV-TIME) belong to the file reader trace; chain, FAT and bitmap-content stubs
(EXFAT-CHAIN, FAT, EXFAT-VAL-BITMAP-001 to EXFAT-VAL-BITMAP-002 and (a dropped record), INV-CHAIN, INV-FAT, (a dropped record), EXFAT-VAL-BITMAP-006, (a dropped record)) to the alloc reader trace.
