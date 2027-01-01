# Reader trace: linux-exfat-reader (v7.3), directories and entry sets

Sources: `linux:fs/exfat/` at v7.3, plus `linux:fs/readdir.c`, `linux:fs/dcache.c`, `linux:fs/namei.c`, `linux:fs/nls/nls_base.c`
for outcomes decided outside the driver. Read from code only; nothing was run. Boot region, mount-time geometry, up-case table and
bitmap loading belong to the boot traces and appear here only where they decide a directory outcome.

Terms: **listed** = returned by readdir; **found** = lookup by name succeeds. The two use different code with different
checks, so a set can be one and not the other.

## Defaults and switches that change outcomes

- `iocharset` defaults to `utf8` (build option `CONFIG_EXFAT_DEFAULT_IOCHARSET`). `linux:fs/exfat/Kconfig:17`, `linux:fs/exfat/super.c:25`, `:850 exfat_init_fs_context`. Any other charset selects the NLS table path. `linux:fs/exfat/super.c:34 exfat_set_iocharset`
- `errors` defaults to remount-ro: every `exfat_fs_error` named below also sets the superblock read-only; `errors=continue` only logs, `errors=panic` panics. `linux:fs/exfat/super.c:849`, `linux:fs/exfat/misc.c:26 __exfat_fs_error`
- `keep_last_dots` is off by default. `linux:fs/exfat/super.c:313 exfat_parse_param`
- `fmask`/`dmask` default to the mounting process's umask. `linux:fs/exfat/super.c:844 exfat_init_fs_context`

## check: entry type classes (EXFAT-INV-DIR-001, EXFAT-CHK-ENTRY-011, EXFAT-VAL-DIR-010)

`linux:fs/exfat/dir.c:323 exfat_get_entry_type`, `linux:fs/exfat/exfat_raw.h:40-60`.

- `00h` = unused (end marker). `01h-7Fh` = deleted. `80h` = invalid.
- `81h/82h/83h` = bitmap, up-case, label. `85h` = file, or directory when the Directory attribute is set. Any other `81h-9Fh` = generic critical primary.
- `A0h-BFh` = benign primary (GUID, Padding, ACL table known; others generic).
- `C0h` stream, `C1h` name, `C2h` ACL, other `C0h-DFh` = critical secondary. `E0h`, `E1h`, other `E0h-FFh` = benign secondary.
- Listing and lookup act only on File entries. Every other primary, known or unknown, critical or benign, in any directory, is skipped without error or log: `81h/82h/83h` in a subdirectory, an unknown critical primary (the driver does not refuse the volume or directory), `80h`, a Padding entry. `linux:fs/exfat/dir.c:123-126 exfat_readdir`, `:1114-1123 exfat_find_dir_entry`
- The secondaries of a skipped primary are skipped too: listing ignores every non-File entry, and lookup only accepts a Stream Extension directly after a File entry. `linux:fs/exfat/dir.c:1054-1061`

## check: end-of-directory marker and deleted entries (EXFAT-VAL-DIR-001, EXFAT-VAL-ENTRY-003, EXFAT-DMG-DIR-017)

- The first `00h` ends both listing and lookup. Entries after it are never seen, and no error is raised. `linux:fs/exfat/dir.c:118-122 exfat_readdir`, `:1028-1038 exfat_find_dir_entry`
- Deleted entries (`05h`, `40h`, `41h`, any `01h-7Fh`) are skipped; their bytes, names and clusters are not read. In lookup they reset the set-matching state. `linux:fs/exfat/dir.c:123`, `:1028-1040`
- A directory with no `00h` ends where its chain ends (FAT end of chain, or the last cluster of a NoFatChain run), with no error. `linux:fs/exfat/dir.c:109`, `:1013`; `linux:fs/exfat/exfat_fs.h:622 exfat_chain_advance`
- On a NoFatChain directory, a readdir position at or past the size ends at once. `linux:fs/exfat/dir.c:228`

## check: set validation in readdir (EXFAT-GRD-ENTRY-009, EXFAT-INV-SET-004, EXFAT-INV-SET-005, EXFAT-DMG-ENTRY-010, EXFAT-CHK-DIR-019, EXFAT-INV-SET-008, EXFAT-GRD-NAME-012)

`linux:fs/exfat/dir.c:745-847 __exfat_get_dentry_set, exfat_get_dentry_set`, `:681 exfat_validate_entry`.

- For each File entry the driver loads SecondaryCount + 1 entries and requires, in this order: Stream Extension; at least one File Name (if SecondaryCount is 2 or more); more File Names; then only benign secondaries. Anything else fails the set.
- A failing set is **silently left out of the listing** (no log, no error); scanning goes on at the next entry. `linux:fs/exfat/dir.c:132-137 exfat_readdir`. This covers:
  - SecondaryCount reaching into `00h`, a deleted entry or the next primary (EXFAT-VAL-ENTRY-004);
  - a File Name or second File entry where the Stream Extension belongs (EXFAT-VAL-ENTRY-005);
  - a secondary with InUse clear inside the set (EXFAT-SET-005);
  - an unknown critical secondary or `C2h` after the names (EXFAT-CHK-DIR-019);
  - a benign secondary before the Stream Extension or among the File Names, or a missing File Name followed by something else (EXFAT-INV-SET-008).
- A secondary with no primary before it is skipped like any non-File entry (EXFAT-DMG-ENTRY-010). `linux:fs/exfat/dir.c:123`
- SecondaryCount too small is not detected: the extra secondaries are outside the set, and the name is cut to what the counted File Name entries hold.
- A valid set advances the readdir position by 1 + SecondaryCount entries. `linux:fs/exfat/dir.c:153`
- Write operations (unlink, rename, inode write-back) load the whole set the same way, so a set that lookup found but that fails here returns `-EIO` there. `linux:fs/exfat/namei.c:795-798 exfat_unlink`

## check: benign secondaries (EXFAT-VAL-ENTRY-006, EXFAT-VAL-ENTRY-004, EXFAT-VAL-ENTRY-005, EXFAT-VAL-ENTRY-006)

- Vendor Extension, Vendor Allocation and unknown benign secondaries (`E2h`) after the names are accepted by listing and lookup and otherwise ignored. A Vendor Allocation's FirstCluster and DataLength are not read or checked. `linux:fs/exfat/dir.c:704-708`, `:1115-1122`
- SecondaryCount up to 255 is accepted; a set spanning many sectors gets a dynamically sized buffer list. `linux:fs/exfat/dir.c:789-797`
- Sector-to-sector steps of a set follow the directory's cluster chain (FAT or NoFatChain). `linux:fs/exfat/dir.c:799-815`
- They are freed only when the file is removed (write path, not traced here). `linux:fs/exfat/dir.c:460 exfat_free_benign_secondary_clusters`

## check: SetChecksum (EXFAT-CHK-ENTRY-008, EXFAT-VAL-ENTRY-002)

- **Never verified** on any read path: listing, lookup and open behave as for a correct checksum. The only checksum code for sets computes and stores it on write. `linux:fs/exfat/dir.c:560 exfat_update_dir_chksum` (callers `dir.c:538`, `linux:fs/exfat/inode.c:108`)
- A later write-back of that inode recomputes it over whatever the set holds. `linux:fs/exfat/inode.c:108 __exfat_write_inode`
- Coverage of the computation: all bytes of all entries except bytes 2-3 of the File entry. `linux:fs/exfat/misc.c:137 exfat_calc_chksum16`

## check: reserved fields and GeneralSecondaryFlags (EXFAT-SET-005, EXFAT-SET-006, EXFAT-INV-SET-009, EXFAT-VAL-DIR-005, EXFAT-VAL-ENTRY-007, EXFAT-INV-SET-009)

- Reserved fields and CustomDefined bytes of File, Stream Extension and File Name entries are not read. `linux:fs/exfat/namei.c:650-692 exfat_find`
- The Stream Extension flags byte is taken whole (`info->flags`). Only the exact value `03h` means contiguous; **every other value means follow the FAT**: `01h`, `00h`, `02h`, and `07h` or any reserved bit beside `03h`. `linux:fs/exfat/namei.c:675-676`; `linux:fs/exfat/exfat_fs.h:525-541 exfat_cluster_walk`; `linux:fs/exfat/exfat_raw.h:31-33`
- AllocationPossible is never tested on the file or directory's stream: flags `00h`/`02h` with a FirstCluster read through the FAT. `linux:fs/exfat/namei.c:672-676`
- So a contiguous file with `07h` or `02h` walks FAT entries its writer never set: a free or bad entry gives `-EIO` (fs error) once a second cluster is needed. A single-cluster file reads normally. `linux:fs/exfat/fatent.c:129-141 exfat_ent_get`; `linux:fs/exfat/cache.c:293-295 exfat_get_cluster`
- When DataLength is 0, flags are ignored and the object is treated as unallocated (FirstCluster replaced by end of chain). `linux:fs/exfat/namei.c:672-674`

## check: names in listing and NameLength against NUL (EXFAT-VAL-NAME-007, EXFAT-VAL-NAME-001, EXFAT-VAL-NAME-008, EXFAT-GRD-NAME-011, EXFAT-VAL-NAME-008, EXFAT-INV-NAME-004, EXFAT-VAL-NAME-008, EXFAT-INV-SET-002)

`linux:fs/exfat/dir.c:15 exfat_extract_uni_name`, `:33 exfat_get_uniname_from_ext_entry`.

- **Listing ignores NameLength.** The name is read from consecutive File Name entries until a `0000h`, an entry that is not `C1h`, or 255 characters.
- A name of 15 or 30 characters with no terminator ends where the File Name entries end. 255 characters in 17 entries are listed whole. `dir.c:50-61`
- `0000h` inside the first NameLength characters truncates the listed name; garbage after a `0000h` is not read (staging-driver form). `dir.c:22`
- Non-zero characters after NameLength with no terminator are listed as part of the name; an extra File Name entry is appended when the one before is full. `dir.c:57-61`
- **Empty name** (SecondaryCount 0 or 1, or first name character `0000h`): the set passes validation with no name, and `exfat_iterate` takes an empty name as end of directory. `linux:fs/exfat/dir.c:246-247`. The position has already moved past the set (`dir.c:153`), so: if the same getdents call had already returned entries (the dots count), the next call resumes after it and only that set is missing; if it is the first set a call meets, that call returns 0 and userspace stops, hiding every later entry. Which happens depends on the caller's buffer boundaries (unobserved).
- NameLength 0 cannot be found by lookup: a looked-up name is never empty. `linux:fs/exfat/namei.c:439`

## check: lookup by hash, length and name (EXFAT-VAL-NAME-004, EXFAT-VAL-NAME-006, EXFAT-VAL-NAME-007, EXFAT-CHK-NAME-010, EXFAT-GRD-NAME-012, EXFAT-VAL-NAME-008, EXFAT-INV-NAME-004)

`linux:fs/exfat/dir.c:977 exfat_find_dir_entry`.

- The driver up-cases the looked-up name with the volume's table and computes NameHash over it. A set is a candidate only if the stored NameHash and NameLength both equal the computed ones. `linux:fs/exfat/nls.c:517-529`; `dir.c:1065-1067`
- Then each File Name entry's characters (up to `0000h`) are compared, both sides up-cased, and the lengths summed must reach exactly NameLength. `dir.c:1076-1112`; `linux:fs/exfat/nls.c:468 exfat_uniname_ncmp`
- A wrong stored NameHash: listed, never found (`-ENOENT` when opening the listed name). Two names with equal hash and length are told apart by the character compare.
- NameLength larger than the characters present (missing File Name entry, or `0000h` inside): not found. NameLength smaller than the characters before the terminator: the compare meets a non-zero stored character against the end of the input, so not found. An extra File Name entry after NameLength is complete: not found (`dir.c:1080-1085`).
- The match completes when the entry count reaches SecondaryCount; remaining entries must be secondaries, **critical or benign**: an unknown critical secondary or `C2h` after the names is found by lookup although listing hides the set. `dir.c:1104-1122`
- A deleted entry, `00h`, primary or `80h` before the count is reached: not found. A benign secondary before the names are complete: not found. `dir.c:1028-1040`, `:1114-1123`
- A prefix name at a multiple of 15 does not match the longer one: the hash/length test rejects it first.

## check: lookup order and duplicate names (EXFAT-DMG-NAME-015, EXFAT-VAL-NAME-006)

- Both of two names equal after up-casing are listed. Lookup returns one of them: the first match from a per-directory cursor left after the previous successful lookup, wrapping to the start; so the winner can depend on earlier lookups. The cursor is reset when the directory changes. `linux:fs/exfat/dir.c:1000-1004`, `:1134-1144`, `:1176-1177`; `linux:fs/exfat/namei.c:626-631`
- Once one is cached, the dentry cache compares case-insensitively and returns it for either spelling. `linux:fs/exfat/namei.c:162 exfat_utf8_d_cmp`
- The cursor restart sets the chain's start cluster without shortening its size, so on a NoFatChain directory with no `00h` a search for a missing name can read clusters past the directory's end before wrapping (a free cluster there gives `-EIO`). From the code; effect unobserved. `linux:fs/exfat/dir.c:1000-1004`, `:619-622`

## check: case folding and surrogate pairs (EXFAT-VAL-NAME-004, EXFAT-VAL-NAME-002, EXFAT-VAL-NAME-005)

- Lookup is case-insensitive through the volume's up-case table (a 0 mapping means identity), not the host's Unicode rules. `linux:fs/exfat/nls.c:452 exfat_toupper`
- utf8: the dentry hash and compare up-case only code points up to U+FFFF; supplementary characters compare exactly. `linux:fs/exfat/namei.c:146-156`, `:184-190`
- The on-disk search up-cases each UTF-16 code unit separately, so surrogate code units go through the volume table too, and a pair split across two File Name entries matches unit by unit. `linux:fs/exfat/nls.c:517-523`, `:468`
- Listing: utf8 combines a pair into one 4-byte sequence (the whole name is assembled first, so a split across entries is transparent). `linux:fs/nls/nls_base.c:203-221 utf16s_to_utf8s`. Another iocharset writes one `_` for a pair. `linux:fs/exfat/nls.c:553-574`

## check: unpaired surrogates per iocharset (EXFAT-NAME-003)

- utf8 listing: a lone high or low surrogate is **dropped** from the name. `linux:fs/nls/nls_base.c:204-216`. A name made only of them becomes empty and acts as the empty-name case above.
- utf8 lookup: input cannot encode a surrogate (`-EILSEQ`), so the file cannot be opened by any name; the shortened listed name fails the length test. `linux:fs/nls/nls_base.c:68-70`; `linux:fs/exfat/namei.c:147-149`; `linux:fs/namei.c:3107-3109`
- Other iocharset listing: each lone surrogate shows as `_`. `linux:fs/exfat/nls.c:553-574`. Looking up that name searches for a literal `_`, which does not match the surrogate: not openable unless another `_` file exists.

## check: characters outside the iocharset (EXFAT-VAL-NAME-004)

- Non-utf8: a character the table cannot encode is listed as `_`, so the listed name does not find it. `linux:fs/exfat/nls.c:441-448 exfat_convert_ucs2_to_char`
- Input bytes the table cannot decode fail in the dentry hash before the driver is reached. `linux:fs/exfat/namei.c:90-93`
- Non-utf8 input longer than 255 characters is cut to 255 and matched; utf8 returns `-ENAMETOOLONG`. `linux:fs/exfat/nls.c:606`, `:511-515`; both refuse more than 1530 bytes. `linux:fs/exfat/namei.c:422-423`

## check: invalid characters and dot names (EXFAT-VAL-NAME-013, EXFAT-VAL-NAME-013, EXFAT-GRD-NAME-014)

- Listing does not filter anything. `"*:<>?|\` and control codes are passed through. `linux:fs/exfat/dir.c:138-140`
- Lookup marks them lossy but lookups accept lossy names (only creation refuses), so such names can be opened. `linux:fs/exfat/namei.c:439`; `linux:fs/exfat/nls.c:517-521`
- `/`: the VFS rejects the name while filling the getdents buffer with `-EIO`; entries before it are returned, and listing cannot get past it. `linux:fs/readdir.c:155-162 verify_dirent_name`, `:359-361 filldir64`; `linux:fs/exfat/dir.c:259-261`. It cannot be looked up (path separator).
- Stored `.` or `..`: listed as further entries beside the VFS's own dots (not filtered, `linux:fs/readdir.c:155`); a path component `.`/`..` is handled by the VFS and never reaches the set. `linux:fs/namei.c:2227 handle_dots`

## check: leading spaces and trailing dots (EXFAT-VAL-NAME-003)

- Leading and trailing spaces are kept and significant. `linux:fs/exfat/namei.c:425-429`
- Default: trailing dots are stripped from the looked-up name (and from hash and compare). `linux:fs/exfat/namei.c:63-72`, `:410`. So `foo.` and `foo...` open `foo`; a stored name ending in a dot is listed with it but cannot be opened (`-ENOENT`, or opens the undotted sibling); a name of dots only gives `-ENOENT`. `namei.c:420-421`
- `keep_last_dots`: nothing is stripped, so dotted names open; creating one is refused (`-EINVAL`). `linux:fs/exfat/namei.c:411-419`

## check: sizes and first cluster at lookup (EXFAT-INV-DIR-005, EXFAT-GRD-DIR-018, EXFAT-VAL-DIR-003, EXFAT-INV-SET-009)

In order, `linux:fs/exfat/namei.c:648-710 exfat_find`:

- only File + Stream Extension are re-read and checked (2 entries), so lookup does not validate the whole set (`:648`);
- FirstCluster outside the heap (including 0 and 1) with DataLength non-zero: warning, DataLength and ValidDataLength become 0: empty file or directory, no error (`:659-664`);
- ValidDataLength above DataLength: warning, clamped (`:666-670`); below is accepted, also on a directory, whose reading ignores it;
- DataLength 0: unallocated, whatever FirstCluster says (`:672-674`);
- ValidDataLength negative as a signed 64-bit value: fs error, `-EIO` (`:695-698`);
- DataLength needing more clusters than are marked used in the bitmap: fs error, `-EIO` (`:700-703`). There is no check that FirstCluster plus length stays inside the heap.
- Listing applies none of these; the entry appears and opening or stat fails. `linux:fs/exfat/dir.c:128-154`

## check: reading file data against chain and ValidDataLength (EXFAT-INV-SET-009)

- Bytes at or past ValidDataLength read as zeros. `linux:fs/exfat/iomap.c:117-133 __exfat_iomap_begin`
- NoFatChain: clusters are FirstCluster + offset; neither FAT nor bitmap is consulted. `linux:fs/exfat/inode.c:164-173 exfat_map_cluster`
- FAT chain shorter than DataLength: the read reaches the end of chain, sets VolumeDirty, raises `broken FAT chain` and returns `-EIO`. `linux:fs/exfat/inode.c:183-193`
- A chain longer than DataLength: the surplus is not read. `linux:fs/exfat/inode.c:144-150`

## check: directory size and chain walking, subdirectories (EXFAT-VAL-DIR-004, EXFAT-VAL-DIR-005, EXFAT-VAL-DIR-007, EXFAT-GRD-DIR-015, EXFAT-GRD-DIR-016)

- A subdirectory's size is its DataLength; its cluster count is DataLength / cluster size, **rounded down**. `linux:fs/exfat/dir.c:86-87`, `linux:fs/exfat/namei.c:622-623`
- NoFatChain: that many adjacent clusters; FAT entries are not read. FAT chain: followed cluster by cluster, adjacent or not, any order. `linux:fs/exfat/exfat_fs.h:526-541`, `:622-641`
- Every directory cluster accessed through an entry read must have its bitmap bit set, else `-EIO`. `linux:fs/exfat/dir.c:619-622 exfat_find_location`
- FAT entry free, bad or out of range inside the walk: fs error, `-EIO`. `linux:fs/exfat/fatent.c:115-148`
- Chain ends **before** DataLength: the directory simply ends there; no error. `linux:fs/exfat/dir.c:109`, `:1013`
- Chain goes on **past** DataLength (FAT): the following cluster is still read; if no `00h` stops it, the next advance returns `-EIO`. `linux:fs/exfat/exfat_fs.h:627-628`
- DataLength not a whole number of clusters: FAT chain reads one cluster more than the rounded-down count, then as above; NoFatChain reads only the rounded-down run. Under one cluster on NoFatChain, readdir lists nothing, while lookup and the child count still read the first cluster and return `-EIO` on leaving it if no `00h` stopped them. `linux:fs/exfat/exfat_fs.h:635-638`, `linux:fs/exfat/dir.c:106-109`
- At lookup of a subdirectory the driver walks it to count child directories; a `-EIO` there (e.g. DataLength under one cluster with no `00h` in the first cluster) makes the directory itself unopenable. `linux:fs/exfat/namei.c:712-721`, `linux:fs/exfat/dir.c:1181-1218 exfat_count_dir_entries`
- After a failed readdir the position moves to the next sector boundary and `-EIO` is returned. `linux:fs/exfat/dir.c:231-244`
- Size limit: readdir stops after min(8388608, ClusterCount+2 clusters' worth of) entries; a DataLength above 256 MB is not itself refused. More than 65536 entries need nothing special. `linux:fs/exfat/dir.c:90-91`, `:109`
- A set straddling sectors or non-adjacent clusters is read through the chain. `linux:fs/exfat/dir.c:799-815`

## check: root directory size and chain (EXFAT-VAL-DIR-008)

- The root has no Stream Extension: it is always a FAT chain, its size the number of clusters counted to end of chain. `linux:fs/exfat/super.c:618-619`, `:360-371 exfat_read_root`
- A loop (no end after ClusterCount steps) or a free/bad/out-of-range link: the mount fails. `linux:fs/exfat/fatent.c:562-582 exfat_count_num_clusters`
- The root's first cluster not marked in the bitmap is warned and marked in memory. Later root clusters that are unmarked give `-EIO` on access. `linux:fs/exfat/super.c:637-646`, `linux:fs/exfat/dir.c:619`

## check: empty directory and dot entries (EXFAT-VAL-DIR-002, EXFAT-VAL-DIR-003)

- `.` and `..` come from the VFS, not from disk. `linux:fs/exfat/dir.c:211 exfat_iterate`
- An allocated directory of zeros lists only the dots. A directory with DataLength 0 and no cluster (zero_size_dir form) lists only the dots and finds nothing, with or without the mount option (the option affects creation). `linux:fs/exfat/dir.c:228`, `:1013`; `linux:fs/exfat/namei.c:672-674`

## check: loops and shared clusters (EXFAT-GRD-DIR-014, EXFAT-VAL-DIR-006)

- No ancestor or FirstCluster check anywhere at lookup. `linux:fs/exfat/namei.c:648-723`
- A subdirectory whose FirstCluster is its parent's or an ancestor's or the root's lists that directory's entries again. Inodes are keyed by the File entry's position (cluster and index). `linux:fs/exfat/namei.c:457-460`, `linux:fs/exfat/inode.c:340 exfat_iget`
- When a path reaches the same entry that is already an ancestor, the lookup finds its inode and the VFS refuses the splice with `-ELOOP` ("would have caused loop"). `linux:fs/dcache.c:3262-3270 d_splice_alias_ops`. Exactly at which depth a given layout hits this is unobserved.
- A FAT chain that loops inside a directory: the walk is bounded by the size-derived cluster count, so entries repeat until `00h`, the count runs out, or `-EIO`. `linux:fs/exfat/exfat_fs.h:627-633`. Lookup also has a ClusterCount guard (`linux:fs/exfat/dir.c:1129-1131`) and the child count a used-clusters guard (`:1214-1217`).
- No depth limit in the driver for deep trees; path length limits are the VFS's. `linux:fs/exfat/namei.c:600`
- Two sets sharing clusters are two independent files; nothing detects it on read. `linux:fs/exfat/namei.c:650-692`

## check: attributes through mode and link count (EXFAT-VAL-ENTRY-001)

- The Directory bit alone decides directory or file. `linux:fs/exfat/dir.c:338-341`, `:260`
- Mode is `0777` masked by dmask or fmask; ReadOnly removes write bits **on files only**. Hidden, System and Archive do not affect mode or listing: hidden files are listed. `linux:fs/exfat/exfat_fs.h:341-351 exfat_make_mode`
- uid and gid come from mount options. `linux:fs/exfat/inode.c:384-385`
- Directory link count is 2 + the number of File entries with the Directory bit before the first `00h`, counted without validating sets. `linux:fs/exfat/namei.c:720`, `linux:fs/exfat/dir.c:1196-1210`

## check: attributes through ioctl (EXFAT-VAL-ENTRY-001, EXFAT-ATTR-002)

- `FAT_IOCTL_GET_ATTRIBUTES` returns the saved attribute, plus Directory for directories, plus ReadOnly for a file with no write bit. `linux:fs/exfat/file.c:433`, `:606-615`; `linux:fs/exfat/exfat_fs.h:354-371`
- Saved bits are Hidden, System, `08h`, Directory, Archive, and ReadOnly only for files whose fmask leaves a write bit. So bit 3 is returned, bits 6-15 are dropped, **ReadOnly on a directory is not reported**, and ReadOnly on a file is lost when fmask clears all write bits. `linux:fs/exfat/exfat_raw.h:75-77`, `linux:fs/exfat/exfat_fs.h:328-338`, `:365-371`
- The root reports Directory only. `linux:fs/exfat/super.c:389`
- Set-attributes keeps only ReadOnly, Hidden, System, Archive (plus Directory); touching System needs `CAP_LINUX_IMMUTABLE`; the root refuses anything but Directory. `linux:fs/exfat/file.c:467-489`
- Name matching is reported as case-folding (`FS_CASEFOLD_FL`). `linux:fs/exfat/file.c:338-348`

## Not covered here

Boot and volume-flag stubs (EXFAT-CASE BOOT, REGION, STATE; EXFAT-INV-BOOT, REGION) belong to the boot reader trace. Nothing was
run, so every outcome above is from the code; items marked unobserved depend on runtime state.
