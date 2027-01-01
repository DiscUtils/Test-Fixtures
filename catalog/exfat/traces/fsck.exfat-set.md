# Trace: fsck.exfat 1.4.5, `fsck.exfat -y -s <image>`, directories and entry sets

Pointers are `exfatprogs:<file>:<line> <symbol>` at 1.4.5. Static reading; nothing was run. Start-up, boot region and root checks
before the directory walk are in the fsck-boot trace. `e[i]` is entry i of a set, `e[0]` the File entry. "Fixed" counts in
`error_count` and `fixed_count`; "silent" means repaired but not counted.

## check: how -y answers, and what is counted

- `-y` answers yes to every problem except `ER_VENDOR_GUID`, which is flagged DEFAULT_NO (`exfatprogs:fsck/repair.c:45 problems`,
  `fsck/repair.c:86 ask_repair`).
- Rename problems (`ER_DE_DOT_NAME`, `ER_DE_DUPLICATED_NAME`, `ER_DE_INVALID_NAME`) take default number 2, the automatic rename
  (`fsck/repair.c:45`, `fsck/repair.c:248 exfat_repair_rename_ask`).
- Any yes sets `dirty` (`fsck/repair.c:143 exfat_repair_ask`).
- The automatic name is `FILE%07d.CHK`, numbered from 0 per directory, skipping names that exist (`fsck/repair.c:216
  generate_rename`, `lib/exfat_dir.c:228 exfat_de_iter_init`). It writes `e[2]`'s 15 characters, NameLength 15 and NameHash
  (`fsck/repair.c:290`).
- Counting: a File set whose read returns non-zero is counted in `exfat_read_children`: >0 fixed, <0 left (`fsck/fsck.c:1528
  read_children`). A successful set read returns 0 even when it changed entries; `check_inode` then finds the SetChecksum
  stale, rewrites it and returns 1, so the set counts as fixed (`fsck/fsck.c:688 check_inode`).
- Entries deleted outside a File set (the default case below) are silent: the summary says "clean", only `dirty` is set.
- Deleting writes 7Fh over the type of a secondary; a File entry is AND-ed to 05h (`fsck/fsck.c:1010 read_file_dentry_set`).

## check: exit code after the directory walk (all set stubs)

- With `-s`, `dirty` is set unconditionally after the walk (`fsck/fsck.c:2253 main`). A run with no problem left therefore exits
  **1**, also on a sound volume; `error_count != fixed_count` gives 4 (`fsck/fsck.c:2281 main`). "Exit 1" below means this.
- A directory entry that cannot be read (-EIO) aborts the walk: exit 8, the bitmap is not written, VolumeDirty stays set
  (`fsck/fsck.c:1519 read_children`, `fsck/fsck.c:2249 main`).

## check: walk order, sets that pass unchanged (EXFAT-VAL-ENTRY-002, EXFAT-VAL-DIR-003, EXFAT-VAL-DIR-006, EXFAT-VAL-DIR-007, EXFAT-VAL-DIR-008)

- Directories are queued as found and read in turn; no depth limit and no entry-count or 256 MB limit is tested
  (`fsck/fsck.c:1641 exfat_filesystem_check`, `fsck/fsck.c:1493 read_children`).
- A directory is queued only if it has the Directory attribute and DataLength != 0 (`fsck/fsck.c:1539`). An unallocated empty
  directory (FirstCluster 0, DataLength 0) is counted and not read; no repair (`fsck/fsck.c:149 check_clus_chain`).
- The root's size is its FAT chain length in clusters (`fsck/fsck.c:276 root_check_clus_chain`, `fsck/fsck.c:1700
  exfat_root_dir_check`).
- The SetChecksum is over all bytes of `e[0]` except 2-3 and all bytes of `e[1..SecondaryCount]` (`lib/exfat_dir.c:605
  exfat_calc_dentry_checksum`, `fsck/fsck.c:626 file_calc_checksum`).
- A valid file set or tree: no message, exit 1 (`-s`).

## check: names and listing that pass (EXFAT-VAL-NAME-007, EXFAT-VAL-NAME-001, EXFAT-VAL-NAME-004, EXFAT-VAL-NAME-002, EXFAT-NAME-003, EXFAT-VAL-NAME-003, EXFAT-VAL-NAME-005, EXFAT-VAL-NAME-006, EXFAT-VAL-NAME-008)

- ceil(NameLength / 15) File Name entries are copied into a zeroed buffer; the name ends at the first 0000h
  (`fsck/fsck.c:869 read_file_dentry_set`, `lib/libexfat.c:1010 exfat_utf16_len`, `lib/exfat_fs.c:19 exfat_alloc_inode`). So
  15, 30 and 255 characters with no terminator, and stale characters behind a 0000h at NameLength, pass.
- Refused characters are only 0000h-001Fh and `" * / : < > ? \ |` (`include/libexfat.h:236 exfat_bad_char`). Surrogates paired or
  not, leading or trailing spaces and periods pass; only exactly "." and ".." are caught (below).
- NameHash and duplicates use the volume's up-case table, one UTF-16 unit at a time (`lib/exfat_dir.c:641 exfat_calc_name_hash`).
  A hash taken over the up-cased name passes. Different names with one NameHash pass: duplicates are keyed by a CRC32 of the
  up-cased name (`fsck/fsck.c:787 check_name_dentry_set`). Prefix pairs are separated by NameLength (`lib/exfat_dir.c:545
  filter_lookup_file`).
- fsck makes no look-up by a user's case. All: exit 1 (`-s`), names unchanged.

## check: attributes, reserved fields, stream flags (EXFAT-VAL-ENTRY-001, EXFAT-ATTR-002, EXFAT-SET-005, EXFAT-SET-006, EXFAT-INV-SET-009, EXFAT-VAL-ENTRY-007, EXFAT-INV-SET-009)

- FileAttributes is only tested for the Directory bit; reserved attribute bits, Reserved1/2/3 and CustomDefined are never looked at
  and are kept (`fsck/fsck.c:821 read_file_dentry_set`, `fsck/fsck.c:650 check_inode`).
- Of GeneralSecondaryFlags only bit 1 (NoFatChain) is read; AllocationPossible and bits 2-7 are not (`fsck/fsck.c:976
  read_file_dentry_set`). With flags 00h or 02h and a valid FirstCluster the clusters are followed and claimed as usual.
- All: no message, exit 1 (`-s`), data kept, given a valid SetChecksum.

## check: SetChecksum (EXFAT-CHK-ENTRY-008)

- Tested first, before any other set check (`fsck/fsck.c:836 read_file_dentry_set`). Mismatch, or an entry past the directory's end
  within SecondaryCount (`lib/exfat_dir.c:275 exfat_de_iter_get`): `ER_DE_CHECKSUM`, yes.
- Only `e[0]` is deleted (skip = 1): fixed. The Stream Extension and File Name entries are then met at top level and deleted one
  by one, silently (`fsck/fsck.c:1568 read_children`).
- Lost: the file. Its clusters stay marked in the bitmap, so `-s` gives their content to `LOST+FOUND/FILE*.CHK` (see orphans).
- Exit 1.
- Consequence for field edits: every check below is reached only if the edit recomputes SetChecksum.

## check: SecondaryCount below 2 (EXFAT-INV-SET-002)

- `ER_DE_SECONDARY_COUNT`, yes: the File entry is deleted (not corrected), fixed (`fsck/fsck.c:846 read_file_dentry_set`). The
  following secondaries are deleted silently at top level. Content to LOST+FOUND with `-s`. Exit 1.

## check: e[1] is not a Stream Extension (EXFAT-INV-SET-004, EXFAT-INV-SET-005, EXFAT-INV-SET-008)

- `e[1].type != C0h` (File Name first, a benign secondary before the Stream Extension, 40h, a second File): `ER_DE_STREAM`, yes:
  `e[0]` and `e[1]` deleted, fixed (`fsck/fsck.c:855 read_file_dentry_set`).
- A File entry at `e[1]` is not deleted and is checked as its own set (`fsck/fsck.c:1017`).
- The rest of the set is deleted silently at top level. Exit 1.

## check: File Name series broken (EXFAT-INV-SET-005, EXFAT-INV-SET-008, EXFAT-GRD-NAME-012)

- An entry in the range `e[2 .. min(ceil(NameLength/15)+1, SecondaryCount)]` that is not C1h: `ER_DE_NAME`, yes
  (`fsck/fsck.c:870 read_file_dentry_set`).
- At `e[2]` (benign secondary between Stream Extension and name, or first name entry 41h): `e[0..2]` deleted, fixed; the rest
  silently at top level. File lost (content to LOST+FOUND).
- At `e[3]` or later: the name is cut to the entries read; NameLength is rewritten (`ER_DE_NAME_LEN`), NameHash if it differs
  (`ER_DE_NAME_HASH`). A Vendor entry at the break is kept; later C1h or 41h entries are removed (`ER_DE_UNKNOWN`) and
  SecondaryCount lowered. Fixed: the file survives with a shortened name.
- NameLength needing more name entries than SecondaryCount holds: no `ER_DE_NAME`; NameLength is set to the characters found,
  NameHash rewritten, fixed (`fsck/fsck.c:750 check_name_dentry_set`). Exit 1.

## check: SecondaryCount reaches too far (EXFAT-GRD-ENTRY-009)

- With a SetChecksum valid over the stated count: the extra entries (00h, deleted, 85h) are each "unknown" in the secondary loop;
  `ER_DE_UNKNOWN` yes, SecondaryCount lowered to the real count (`fsck/fsck.c:912`, `fsck/fsck.c:995 read_file_dentry_set`). Fixed;
  the file and the following set survive (skip uses the lowered count, `fsck/fsck.c:1007`). Exit 1.
- With the count alone edited (checksum stale) or reaching past the directory's end: the SetChecksum path, the file is lost.
- An extra 00h entry that is inside the old reach is left and may then be met as the end marker (see below).

## check: unknown secondaries, critical or benign (EXFAT-CHK-DIR-019, EXFAT-VAL-ENTRY-006, EXFAT-CHK-ENTRY-011)

- After the name entries, any type other than E0h and E1h (C2h, E2h, a surplus C1h, 80h, a deleted 40h/60h): `ER_DE_UNKNOWN`,
  yes (`fsck/fsck.c:961 read_file_dentry_set`). No distinction between critical and benign.
- Vendor entries behind it are moved up, SecondaryCount is lowered, SetChecksum rewritten: fixed. The file is kept. The leftover
  slots at the old end are deleted silently at top level.
- An unknown entry's own allocation is not followed; its clusters stay marked and go to LOST+FOUND with `-s`. Exit 1.

## check: benign secondaries (EXFAT-VAL-ENTRY-006, EXFAT-VAL-ENTRY-004, EXFAT-VAL-ENTRY-005)

- E0h and E1h are accepted and kept, any number up to SecondaryCount 255 (`fsck/fsck.c:914 read_file_dentry_set`).
- A zero VendorGuid: `ER_VENDOR_GUID` is asked and answered **no** even under `-y`; nothing changes, not counted
  (`fsck/fsck.c:921`).
- E1h: its FirstCluster/DataLength go through the same chain check as a file's (NoFatChain from its flags), before the file's own
  stream; faults truncate the Vendor entry (`fsck/fsck.c:925`, `fsck/fsck.c:136 check_clus_chain`). DataLength 0 with NoFatChain:
  the flag is cleared (`fsck/fsck.c:945`).
- Valid sets: no message, exit 1 (`-s`).

## check: NameLength 0 (EXFAT-GRD-NAME-011)

- No name entry is read; NameHash is compared with 0 and rewritten if it differs (`fsck/fsck.c:776 check_name_dentry_set`).
- With SecondaryCount 2 the empty name counts as a dot name (`fsck/fsck.c:814 handle_dot_dotdot_filename`):
  `ER_DE_DOT_NAME`, `e[2]` gets `FILE0000000.CHK`, NameLength 15 (the decoder converts the whole zero buffer, so it does not
  fail on the empty name, `lib/libexfat.c:1066 exfat_utf16_dec`).
- The secondary loop still starts at `e[2]` (computed for NameLength 0), so that name entry is "unknown", removed, and
  SecondaryCount becomes **1** (`fsck/fsck.c:903`, `fsck/fsck.c:912`, `fsck/fsck.c:995`). `e[2]` is then deleted at top level.
- With SecondaryCount above 2: no rename, all name entries removed, SecondaryCount 1.
- Counted fixed, exit 1, but the result is not sound: a second run deletes the File entry (SecondaryCount below 2). Phase 2 to
  confirm.

## check: NameLength against the stored characters (EXFAT-VAL-NAME-008, EXFAT-INV-NAME-004, EXFAT-VAL-NAME-008)

- `ER_DE_NAME_LEN`, yes: NameLength is set to the distance to the first 0000h in the entries read, when that is not 0
  (`fsck/fsck.c:750 check_name_dentry_set`). Then NameHash is checked over the new length.
- A 0000h inside NameLength: the name is shortened to it (EXFAT-INV-NAME-004). A 0000h as the **first** character leaves the length 0,
  so NameLength is not changed; the 0000h then fails the character check and the set is renamed (`ER_DE_INVALID_NAME`,
  `fsck/fsck.c:751`, `fsck/fsck.c:762`).
- Non-zero characters behind NameLength in the same entry, no 0000h: NameLength **grows** to take them in; they become part of the
  name (EXFAT-VAL-NAME-008). Stale characters after a 0000h standing at NameLength are ignored and kept.
- More name entries than ceil(NameLength/15): the surplus is removed as unknown, SecondaryCount lowered (EXFAT-VAL-NAME-008,
  `fsck/fsck.c:961`). If the name fills the used entries exactly, NameLength is not raised.
- Fixed, exit 1.

## check: NameHash (EXFAT-CHK-NAME-010)

- `ER_DE_NAME_HASH`, yes: NameHash rewritten from the name with the volume's up-case table; SetChecksum rewritten: fixed, nothing
  lost, exit 1 (`fsck/fsck.c:776 check_name_dentry_set`).

## check: forbidden characters (EXFAT-VAL-NAME-013, EXFAT-VAL-NAME-013)

- `ER_DE_INVALID_NAME`: "filename has invalid character", renamed to `FILE%07d.CHK` (`fsck/fsck.c:762 check_name_dentry_set`,
  `include/libexfat.h:236 exfat_bad_char`). Surplus old name entries are removed and SecondaryCount lowered
  (`fsck/fsck.c:896 read_file_dentry_set`). The old name is lost, the data kept. Fixed, exit 1.
- A renamed set is not checked for hash or duplicates again (the function returns, `fsck/fsck.c:770`).

## check: names "." and ".." (EXFAT-GRD-NAME-014)

- Only when SecondaryCount == 2 and NameLength <= 2 and all characters are periods (`fsck/fsck.c:903 read_file_dentry_set`,
  `fsck/fsck.c:803 handle_dot_dotdot_filename`): `ER_DE_DOT_NAME`, renamed to `FILE%07d.CHK`; fixed, exit 1. A directory so named
  keeps its contents.
- A "." set carrying a Vendor entry (SecondaryCount 3) is not caught.

## check: duplicate names (EXFAT-DMG-NAME-015)

- A second set with the same CRC32 of the up-cased name triggers a look-up of the first set on disk whose stored name is
  **byte-identical** (`fsck/fsck.c:701 handle_duplicated_filename`, `lib/exfat_dir.c:521 filter_lookup_file`).
- Exact duplicate: the later set is renamed to `FILE%07d.CHK` (`ER_DE_DUPLICATED_NAME`), fixed, exit 1; both files kept.
- Names differing only in case: the look-up finds the set itself, so nothing is done: **not detected**, exit 1 (`-s`), both kept.
- If the set on disk does not match its own repaired name (NameLength fixed in the same pass, earlier name differing in case), the
  look-up returns not-found as an error and the set counts as left, exit 4 (`fsck/fsck.c:709`). `unobserved`.

## check: ValidDataLength (EXFAT-INV-DIR-005)

- ValidDataLength > DataLength, files and directories: `ER_FILE_VALID_SIZE`, yes: set to DataLength, fixed
  (`fsck/fsck.c:980 read_file_dentry_set`).
- ValidDataLength < DataLength is not tested, also for a directory: no message, the directory is read in full by DataLength,
  exit 1 (`-s`).

## check: cluster chain of a file or directory (EXFAT-GRD-DIR-014, EXFAT-GRD-DIR-018, EXFAT-VAL-DIR-004, EXFAT-VAL-DIR-005)

All in `fsck/fsck.c:136 check_clus_chain`. `count` is the clusters accepted, `need` = ceil(DataLength / cluster size). A truncation
sets DataLength = count x cluster size (a whole number of clusters), lowers ValidDataLength if larger, sets FirstCluster 0 if
count is 0, writes EOF into the last kept FAT entry (FAT chains only) (`fsck/fsck.c:251`). Each is fixed, exit 1; cut clusters stay
marked and go to LOST+FOUND with `-s`.

| Condition | Problem | Under -y |
|---|---|---|
| DataLength 0 with FirstCluster != 0, or DataLength > 0 with FirstCluster outside the heap | `ER_FILE_FIRST_CLUS` (`:153`) | size 0, FirstCluster 0 |
| chain goes on after `need` clusters | `ER_FILE_SMALLER_SIZE` (`:165`) | DataLength **rounded up** to `need` clusters, rest cut |
| cluster already claimed (cross-link, loop) | `ER_FILE_DUPLICATED_CLUS` (`:182`) | cut before it |
| cluster free in the bitmap | `ER_FILE_INVALID_CLUS` (`:193`) | walk goes on, bit set at the end; entries unchanged, silent |
| FAT entry FFFFFFF7h | `ER_FILE_INVALID_CLUS` (`:206`) | cut before the cluster whose entry says BAD |
| FAT entry outside the heap | `ER_FILE_INVALID_CLUS` (`:215`) | cut after that cluster |
| chain ends before `need` | `ER_FILE_LARGER_SIZE` (`:240`) | DataLength lowered |

- NoFatChain (EXFAT-VAL-DIR-005): the run FirstCluster .. +need-1 is claimed; FAT entries are never read, stale or zero ones pass
  (`fsck/fsck.c:166`, `lib/libexfat.c:1933 exfat_get_inode_next_clus`). A run leaving the heap is cut without a question.
- A fragmented, out-of-order chain (EXFAT-VAL-DIR-004) passes.
- A subdirectory pointing at itself, an ancestor or the root (EXFAT-GRD-DIR-014): that cluster is already claimed, so
  `ER_FILE_DUPLICATED_CLUS` cuts it to size 0; it is not descended, the loop ends. Between two siblings the later one loses.
- A directory with FirstCluster 0 or out of the heap (EXFAT-GRD-DIR-018) becomes an empty directory; its old contents go to LOST+FOUND
  only if their bitmap bits are set.

## check: directory size (EXFAT-GRD-DIR-015, EXFAT-GRD-DIR-016)

- A DataLength not matching the chain is handled by the table above: a shorter value cuts the directory (entries beyond are lost as
  names), a longer one is lowered; the result is a whole number of clusters. Fixed, exit 1.
- DataLength not a multiple of the cluster size but with the right cluster count (or NoFatChain): "directory size is not
  divisible", no repair offered; the set counts as left, **exit 4**, and the directory is **not read**
  (`fsck/fsck.c:680 check_inode`, `fsck/fsck.c:1042 read_file`).
- The unread directory's children are then unclaimed, so `-s` also gives their clusters to LOST+FOUND files while the directory
  still points at them: a cross-link made by the repair (`fsck/fsck.c:2253 main`, `fsck/fsck.c:1761 rescue_orphan_clusters`).
- Above 256 MB (EXFAT-GRD-DIR-016): no test. A DataLength edited alone is lowered to the chain length (`ER_FILE_LARGER_SIZE`); a
  really allocated directory that large is accepted. "Greater than cluster heap" (`fsck/fsck.c:662`) appears unreachable, since
  the chain check has already cut the size.

## check: empty file with NoFatChain

- DataLength 0 with NoFatChain: `ER_FILE_ZERO_NOFAT`, the flag is cleared, fixed, exit 1 (`fsck/fsck.c:670 check_inode`). Also
  follows a truncation to 0 of a contiguous file.

## check: entry types at top level (EXFAT-INV-DIR-001, EXFAT-VAL-DIR-010, EXFAT-DMG-ENTRY-010, EXFAT-CHK-ENTRY-011, EXFAT-VAL-ENTRY-003)

`fsck/fsck.c:1527 read_children`:
- 85h starts a set. 01h-7Fh (deleted, EXFAT-VAL-ENTRY-003) are skipped; their old names and clusters are not looked at. A deleted set
  whose bitmap bits are still set is recovered by `-s`.
- 81h, 82h, 83h, A0h are accepted only in the root.
- Every other type, in any directory: `ER_DE_UNKNOWN`, yes, the entry is deleted, silently (summary "clean", exit 1). This covers
  unknown critical primaries and root-only entries in a subdirectory (EXFAT-INV-DIR-001), benign primaries such as A1h and each of
  their secondaries, also in the root (EXFAT-VAL-DIR-010: deleted), a stray C0h or C1h (EXFAT-DMG-ENTRY-010) and 80h (EXFAT-CHK-ENTRY-011).
- An orphan secondary's or deleted primary's clusters stay marked and go to LOST+FOUND with `-s`.

## check: end-of-directory marker (EXFAT-VAL-DIR-001, EXFAT-VAL-DIR-002, EXFAT-VAL-DIR-004, EXFAT-DMG-DIR-017)

- A directory ending exactly at its last cluster with no 00h ends at DataLength (`lib/exfat_dir.c:275 exfat_de_iter_get`). No
  '.' or '..' is expected; a cluster of zeros is an empty directory. Sets straddling sectors or non-adjacent clusters are read
  through the chain (`lib/exfat_dir.c:171 read_block`). All: exit 1 (`-s`).
- At 00h the rest of the directory is scanned (`fsck/fsck.c:1374 scan_unused_dentry`). All zero: stop.
- A non-zero type byte later (EXFAT-DMG-DIR-017): `ER_DE_UNUSED`, yes: the 00h entries before it are overwritten with 7Fh, fixed; the
  walk goes on, so the sets behind the marker are checked and **become visible** (`fsck/fsck.c:1430 check_unused_dentry_slow`).
  Exit 1.

## check: orphan clusters under -s, and the bitmap write

- Orphan = marked in the on-disk bitmap and claimed by nothing. With any, `LOST+FOUND` is created in the root (or reused) and each
  contiguous orphan run becomes one NoFatChain file `FILE%07d.CHK`, DataLength = ValidDataLength = whole clusters, numbered by its
  entry index in LOST+FOUND (`fsck/fsck.c:1761 rescue_orphan_clusters`). Failures are ignored; not counted in the summary.
- The written bitmap is on-disk OR claimed: fsck sets missing bits and never clears one (`fsck/fsck.c:1596 write_bitmap`).
