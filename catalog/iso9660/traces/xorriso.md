# Writer trace: xorriso (libisoburn and libisofs 1.5.8.pl02), areas directory, rockridge, volume, file, joliet, eltorito, session, tree and zisofs

Paths: `libisofs:libisofs/...` at release-1.5.8.pl02, `libisoburn:...` at release-1.5.8.pl02. `-as mkisofs` is the same writer (`xorrisofs` keys).
Nothing here was observed by running the program; `unobserved` marks what the code read does not settle.

## xorriso:-compliance

Path: `-compliance` -> `Xorriso_relax_compliance` (libisoburn:xorriso/write_run.c:2595) sets bits and fields; `Xorriso_make_iso_write_opts` (libisoburn:xorriso/write_run.c:880) copies them into the libisoburn options; libisoburn:libisoburn/isoburn.c:418-460 copies those into `IsoWriteOpts`.

- **Defaults** (applied at start, libisoburn:xorriso/base_obj.c:554; set libisoburn:xorriso/write_run.h:22): `deep_paths`, `long_paths`, `always_gmt`, `rec_mtime` (all trees), old RR (`rrip_version_1_10` and `aaip_susp_1_10`), `only_iso_version`, `no_j_force_dots`, relaxed volume attributes. Level 3 (libisoburn:xorriso/base_obj.c:141), no Joliet (143), AAIP off (159), hard links off, untranslated names off (174), no relocation directory (172), max 31 CE entries per file.
- `clear`/`strict` removes every relaxation; `default` restores the above (write_run.c:2615-2633). An unknown rule or bad value is refused and the previous bits restored.
- Names: `omit_version`, `long_names` (37 characters), `untranslated_names` (= len -1) or `untranslated_name_len=N` (checked by `iso_write_opts_set_untranslated_name_len`, libisofs:libisofs/ecma119.c:4284: -1 means the maximum `ISO_UNTRANSLATED_NAMES_MAX`, larger or other negative values refused), `allow_dir_id_ext`, `no_force_dots`, `lowercase`, `full_ascii`, `7bit_ascii` (write_run.c:2635-2722).
- Paths: `deep_paths[_off]`, `long_paths[_off]` (write_run.c:2675-2685).
- Times: `always_gmt[_off]`, `rec_mtime[_off]`, `rrip_tf_long`/`short`/`y1900`/`year0` (write_run.c:2740-2760, 2850-2862).
- Rock Ridge: `new_rr` (= RRIP 1.12 and SUSP 1.12 for AAIP) or `old_rr`; `aaip_susp_1_10/1_12` (write_run.c:2764-2787). `max_ce_entries=1..100000`, `max_ce_drop=off|xattr|xattr_acl` (libisoburn:xorriso/write_run.c:2595; passed on at write_run.c:1002).

## xorrisofs:-iso-level

Name rules (`iso_get_ecma119_name`, libisofs:libisofs/ecma119_tree.c:34-160). Level 1: files 8.3, directories 8. Level 2/3: files 30 characters of name+extension, directories 31. Level 4 does not change the level: it adds the ISO 9660:1999 tree (libisoburn:xorriso/emulators.c:1755-1770); any other value outside 1..4 fails.

- Character map (`map_fileid_char`, libisofs:libisofs/util.c:830): `/` -> `_`; d-characters kept; lowercase upcased (kept with `lowercase` or `full_ascii`); everything else `_` (kept with `full_ascii`; `7bit_ascii` keeps other 7-bit characters). The name is first converted to ASCII (`str2ascii`), except with untranslated names.
- Level 1 file (`iso_1_fileid`, util.c:892): split at the last dot (a leading-dot name longer than 4 counts as having no extension); name cut to 8, extension to 3; a dot is always written for files (`A.` then `;1`) unless `no_force_dots`; with no extension, inner dots become `_`.
- Level 2/3 file (`iso_2_fileid`, util.c:960): when longer than 31, the extension is cut first but keeps 3, the name takes the rest of 30.
- Version `;1` is appended to every non-directory record unless `omit_version`, `long_names` or untranslated names (`need_version_number`, libisofs:libisofs/ecma119.c:456). It is not part of the in-memory ISO name. The number is always 1.
- Directory names get no dot and no version, unless `allow_dir_id_ext` (then they go through the file rule with no forced dot, ecma119_tree.c:105-145).
- **Collisions** (`mangle_single_dir`, ecma119_tree.c:647): equal ISO names in one directory are renumbered with 1 to 7 digits replacing the end of the name (all members, starting at 0), extension kept (level 1: 3 characters; a too long extension is cut, not below 3); then the directory is re-sorted. With untranslated names a collision fails the run. Max lengths used: level 1 12/8, else 31, `long_names` 37 (ecma119_tree.c:886).

## xorrisofs:-l

`-l`/`-full-iso9660-filenames` selects level 2 (libisoburn:xorriso/emulators.c:2377, 1305-1316). Native level is already 3.

## xorrisofs:-d

`-d`/`-omit-period` -> `no_force_dots` (emulators.c:2385, 1294): a file without extension gets no trailing dot.

## xorrisofs:-N

`-N` -> `omit_version` (emulators.c:2371, 1319).

## xorrisofs:-max-iso9660-filenames

-> `long_names` (emulators.c:2383): file name+extension up to 36 plus dot, directory 37, no `;1` (ecma119_tree.c:80, 112; ecma119.c:456).

## xorrisofs:-allow-lowercase

-> `lowercase` (emulators.c:2391).

## xorrisofs:-relaxed-filenames

-> `7bit_ascii` (emulators.c:2393).

## xorrisofs:-U

-> `no_force_dots:long_paths:long_names:omit_version:full_ascii:lowercase` (emulators.c:2357, 1331-1335). Level stays as chosen; `long_names` takes precedence over it (ecma119_tree.c:80).

## xorrisofs:-untranslated_name_len

-> `untranslated_name_len=N` (emulators.c:2363). Names are recorded byte for byte, no `;1`, no collision handling; a name longer than N fails with "needs translation" (ecma119_tree.c:64-78, 108-111).

## xorrisofs:-allow-multidot

`-allow-multidot`, `-allow-leading-dots`, `-ldots`, `-L`, `-no-iso-translate`, `-T` and `-sort` are accepted and ignored (libisoburn:xorriso/emulators.c:760-776). `-hidden`, `-rrip110`, `-rrip112` are in the known-option lists (emulators.c:636, 671) and no handler was found: skipped, so no existence-bit hiding and no version switch.

## check: record order

`sort_tree` sorts each directory by `strcmp` of the ISO name without version, ties (before mangling) by the real name (libisofs:libisofs/ecma119_tree.c:591-640). `.` and `..` are written first (libisofs:libisofs/ecma119.c:1065). This is byte order, not the space-padded name-then-extension comparison of ECMA-119 9.3.

## xorrisofs:--sort-weight

`--sort-weight W path`, `--sort-weight-list`, `--sort-weight-patterns` (emulators.c:2336-2345, 2795; native `-find ... -exec sort_weight`, libisoburn:xorriso/iso_manip.c:2842) change only the order of file **data** extents: higher weight first, ties in directory-tree order (libisofs:libisofs/filesrc.c:217-299; order of collection: depth first over the sorted tree, libisofs:libisofs/ecma119.c:5108-5130). Directory records stay in name order. If some file sources are not collected by the tree walk (for example hidden ones), libisofs falls back to its rbtree order and warns "not surely reproducible" (filesrc.c:283-291).

## check: sector ends

A record that does not fit in the rest of a 2048-byte block starts the next block; the rest is zero. Size computation and writing use the same test (`calc_dir_size`, libisofs:libisofs/ecma119.c:498; `write_one_dir`, 1065). A record that exactly fills the block stays in it (`>` test). The directory Data Length is a multiple of 2048. Record length is at most 254 (libisofs:libisofs/rockridge.c:1581 `rrip_calc_len`, `space = 254 - used_up`). Padding byte after an even-length identifier; records are even (ecma119.c:473, 758). Volume sequence number is always 1; flags are only Directory (02) and multi-extent (80); XA length 0 (ecma119.c:758-870, 1220).

## check: times and zone

- Directory record date (7 bytes): node mtime with `rec_mtime` (default), else the image "now" (libisofs:libisofs/ecma119.c:825-830). Same rule in `.`/`..`.
- **Zone**: `always_gmt` is in the default set, so the offset byte is 0 and fields are UTC. With `-compliance always_gmt_off` local time with offset = `tm_gmtoff / 60 / 15`; offsets above 52 or below -48 fall back to GMT (libisofs:libisofs/util.c:1619-1656).
- Years: below 1900 clamps to 1900-01-01 00:00:00, above 2155 to 2155-12-31 23:59:59 (util.c:1656-1675).
- RRIP TF: flags 0x0E (modify, access, attributes), short form 26 bytes: mtime, atime, ctime (libisofs:libisofs/rockridge.c:215-270). Long form (flag bit 7, 17-byte stamps) when `rrip_tf_long` (`-long-rr-time`) or a time is above 5680281600 or below -2208988800 (seconds since 1970) (without `rrip_tf_y1900`, which clamps to 1900) (rockridge.c:1531-1578, limits rockridge.h:96-100). The long TF comes after NM/SL and may lie in the continuation area (rockridge.c:1490).
- Volume descriptor: creation and modification = now, expiration and effective = sixteen '0' plus zone 0, unless set by `-volume_date`/`-volid` options (libisofs:libisofs/ecma119.c:897).
- "Now" is the clock, or derived from a volume UUID or set volume times (ecma119.c:2889-2926).

## xorrisofs:-r

`-r` (emulators.c:2069, 1324) runs `mkisofs_r` over the whole tree after the pathspecs (emulators.c:2761-2766; libisoburn:xorriso/iso_manip.c:2132): uid and gid 0, r for all, no w for anyone, x for all if any x, suid/sgid/sticky removed. `-R` (and the default) keeps the disk's uid, gid and mode (libisoburn:xorriso/write_run.c:939). `-r` does not alter times.

## xorrisofs:-hide

`-hide`, `-hide-joliet`, `-hide-hfsplus` and their `-list` forms (emulators.c:1799-1822, 1167 `Xorriso_genisofs_hide`): a pattern with `/` acts on disk paths, else on leaf names. Native: `-hide` (libisoburn:xorriso/opts_d_h.c:2881). The node gets `LIBISO_HIDE_BUT_WRITE` plus the tree bits (libisoburn:xorriso/iso_manip.c:2435-2447): no directory record in the hidden tree, the file's data is still written (libisofs:libisofs/ecma119_tree.c:419-432, `add_to_hidden_list`). Hidden symlinks and special files are dropped; a hidden directory hides its whole subtree. No flag bit marks anything as hidden.

## xorrisofs:-rock

Rock Ridge is on by default in xorriso (native and `-as mkisofs`); `-R`/`-r` keep it on; only `--norock` (native `-rockridge off`) turns it off (emulators.c:2061-2072). Without it symlinks and special files are ignored with a note (libisofs:libisofs/ecma119_tree.c:405-590 `create_tree`).

## check: SUSP and RRIP entries

`rrip_get_susp_fields` (libisofs:libisofs/rockridge.c:1801) appends in this order:

1. `SP` (7 bytes, BE EF, LEN_SKP 0): root `.` only (rockridge.c:928).
2. `ES`: only with AAIP and SUSP 1.12 (not default).
3. No `RR` entry: the only definition of `Libisofs_with_rrip_rR` is inside a comment (libisofs.h:10280), so rockridge.c:542-562 is not compiled. Observed in the run of 2026-12-27.
4. `PX`: 36 bytes by default (no inode). 44 bytes with `new_rr` or with hard links on (`--hardlinks`, `-hardlinks on`; libisoburn:libisoburn/isoburn.c:424-425) (rockridge.c:184-213). mode, nlink, uid, gid, each both-endian.
5. `TF` short.
6. Type: `PL` in `..` of a relocated directory, `RE` in its record, `PN` (20 bytes, block and char devices only; dev_t high in "high", low 32 bits in "low") for devices, `CL` for a relocation placeholder (rockridge.c:282-400).
7. For ordinary records: `NM` (every record, also when equal to the ISO name), `CE` if needed, `SL`, `ZF`, AAIP `AL`, long `TF`.
8. `.` and `..`: no `NM` with RRIP 1.10. With `new_rr`, `NM` of length 5 with flags CURRENT (02) or PARENT (04).
9. Root `.` additionally: `CE`, and in the continuation area `ER`, then the AAIP `ER` (only SUSP 1.12), the root's AL and long TF.

- Default `ER`: 237 bytes, `RRIP_1991A`, descriptor 84, source 135, version 1. `new_rr`: 182 bytes, `IEEE_1282` (rockridge.c:767-835). AAIP `ER` (160 bytes, `AAIP_0200`) is written only with AAIP and SUSP 1.12 (rockridge.c:840; `aaip_susp_1_10` default).
- No `PD`, `ST` or `SF` are written by this code; a single zero byte pads an odd system use area (end of `rrip_get_susp_fields`).
- Name bytes are converted from input to output charset (`iso_get_rr_name`, rockridge.c:406); equal charsets copy raw bytes. Node names are at most 255 bytes (libisofs:libisofs/node.h:43); xorriso's `-file_name_limit` (default 255, libisoburn:xorriso/base_obj.c:391) governs longer disk names; its exact truncation form is unobserved.
- AAIP is off by default, so no AL, no ACL or xattr entries (`--acl`, `--xattr`, `--md5`, `--hardlinks` turn parts on).

## check: NM continuation

`rrip_get_susp_fields` (libisofs:libisofs/rockridge.c:1801), NM via `rrip_add_NM` (460; a piece above 250 bytes is an internal error). A name that fits (5 + length in the space left of 254) is one NM with flags 0. Otherwise a 28-byte `CE` is reserved, the record takes a first NM with flags 01 (CONTINUE) filling the record, and the rest goes into the continuation area as a second NM with flags 0. With a 255-byte name there are two pieces at most.

## check: symbolic link components

`rrip_get_susp_fields`, `rrip_add_SL` (libisofs:libisofs/rockridge.c:582). The target string is split at `/`:

- A first empty component (absolute target) gets ROOT (08), length 0.
- `.` -> CURRENT (02), `..` -> PARENT (04), length 0.
- Any other empty component (`a//b`, trailing `/`) is written as flags 0, length 0. So the target `/` alone gives ROOT followed by an empty component.
- If the whole `SL` (5-byte header plus 2+len per component) fits in the record after NM, it is there. Otherwise **all** SL entries go to the continuation area.
- In the continuation area an `SL` is at most 255 bytes: components that would overflow start a new `SL`; earlier ones carry entry flag 01 (CONTINUE).
- A component longer than 248 bytes is split into two component records, the first with component flag 01, across two `SL` entries (the first piece fills the current SL if the remainder then fits one record, else 248 bytes).
- The record of a symlink has data length 0 and the location of the shared empty-file block (libisofs:libisofs/ecma119.c:758-870); PX mode is S_IFLNK; `;1` is appended to its ISO name.
- Whether the disk reader normalises the target before it reaches libisofs is unobserved.

## check: continuation areas

Planning `rrip_calc_len` (libisofs:libisofs/rockridge.c:1581), writing `write_one_dir` (libisofs:libisofs/ecma119.c:1065), `rrip_write_ce_fields` (rockridge.c:2472).

- Used only when an entry set does not fit the record (always for the root's `ER`). All areas of one directory's records are packed one after another, in record order, starting in the block that follows the directory's extent; the next directory's extent follows the area (`calc_dir_pos`, ecma119.c:590). Block = dir block + dir blocks + offset/2048; offset = offset % 2048 (`susp_add_CE`, rockridge.c:905).
- An area never crosses a block: if the next entry plus a 28-byte CE would, a `CE` is appended (pointing to offset 0 of the next block), the block is zero padded and writing continues there (`susp_append_ce`, rockridge.c:68-135). Lengths are fixed up afterwards (`susp_update_CE_sizes`, rockridge.c:2370).
- The total per directory is rounded up to whole blocks.
- More than `max_ce_entries` (31) continuations for one file: non-isofs xattrs, then ACLs, are dropped and planning retried; then the run fails (`ISO_TOO_MANY_CE`) (rockridge.c:1710-1745).

## xorrisofs:-D

`-D`/`-disable-deep-relocation` -> `deep_paths:long_paths` (emulators.c:2576, 2813), which are already the default. Thus by default **nothing is relocated**, in native and `-as mkisofs` mode, and trees deeper than 8 or paths above 255 are written as they are (libisofs:libisofs/ecma119_tree.c:1259 `ecma119_tree_create`, relocation only if `!allow_deep_paths`).

## xorriso:-rr_reloc_dir

Native `-rr_reloc_dir NAME` (libisoburn:xorriso/opts_p_z.c:856 `Xorriso_option_rr_reloc_dir`; a `/` or >255 bytes refused) only names the directory; relocation also needs `-compliance deep_paths_off`. `xorrisofs -rr_reloc_dir NAME` and `-hide-rr-moved` (`.rr_moved`) also set `deep_paths_off:long_paths_off` (emulators.c:2582-2602).

Relocation (`reorder_tree`, `reparent`, `create_placeholder`, libisofs:libisofs/ecma119_tree.c:922-1090):

- Guard: the directory's level is above 8, or its path length plus its longest child name exceeds 255.
- Destination: the root-level directory with that name, else the root itself. If the directory does not exist and some directory reaches depth 8, it is created with the root's permissions before writing (`make_reloc_dir_if_needed`, ecma119.c:3889).
- In the old parent: a placeholder with the same ISO name, type file, length 0, location = empty block, with `CL` = block of the real directory; like a directory it gets no `;1` (`need_version_number`, libisofs:libisofs/ecma119.c:456).
- In the relocated directory: its record in the new parent carries `RE`, its `..` carries `PL` = original parent's block. `..` still describes the new parent record.
- An auto-created relocation directory gets `RE` itself (`rr_reloc_flags` bit 0 default, libisoburn:xorriso/base_obj.c:173; ecma119_tree.c:170, rockridge.c:1870). An existing user directory of that name does not. Its contents are not relocated again.
- The destination is re-mangled, so equal names get digits (libisofs:libisofs/ecma119_tree.c:1259 `ecma119_tree_create`).

## xorriso:-rockridge

`off` omits all system use entries and continuation areas. Without Rock Ridge and `deep_paths_off`, a directory deeper than 8, or `long_paths_off` with a path above 255, is refused with a message (libisofs:libisofs/ecma119_tree.c:433-455).

## base: xorriso default

Options: `xorriso -as mkisofs -o base.iso tree` with no other options, `tree/` holding `a.txt`, `dir1/b.txt`, `dir2/c.txt`, each 1..2048 bytes, no symlinks, no hard links.

Effective settings: ISO level 1 forced by the emulation on the first pathspec unless `-iso-level` given; `allow_dir_id_ext`; `rec_mtime`; emulated TOC off (libisoburn:xorriso/emulators.c:1500-1530); Rock Ridge 1.10 (PX 36, `RRIP_1991A`), always GMT, no Joliet, no AAIP, no md5. The first session starts at LBA 0 (libisoburn:libisoburn/isoburn.c:505-512). Padding 300 KiB = 150 blocks, added after the filesystem by the track definition (libisoburn:xorriso/base_obj.c:287; write_run.c:228-285; CD minimum 300 blocks does not apply to a file).

Layout (2048-byte blocks):

| Block | Content | How |
|---|---|---|
| 0-15 | system area, zero | |
| 16 | PVD | ecma119.c:958 |
| 17 | terminator (FF, CD001, 1) | ecma119.c:1828 |
| 18 | root directory, length 2048 | |
| 19 | root continuation area: `ER` at offset 0, 237 bytes, rest zero | |
| 20 | `DIR1`, length 2048 | |
| 21 | `DIR2`, length 2048 | |
| 22 | L path table (size 34) | |
| 23 | M path table | |
| 24-31 | zero padding to block 32 (`mspad`, ecma119.c:1508) | |
| 32 | shared zero block for files without content (ecma119.c:3517; filesrc.c:268-272) | |
| 33, 34, 35 | data of `a.txt`, `dir1/b.txt`, `dir2/c.txt` | tree order (filesrc.c, weights equal) |
| 36-185 | 150 blocks of padding | |

PVD: volume space size 186 (the 150 padding blocks count; read on a built image), block size 2048, path table size 34, L table 22, M table 23, root record extent 18 length 2048. File length 186 * 2048 = 380928 bytes.

Formulas: N directories in pre-order (each directory, then its subdirectories in name order) take `ceil(len/2048)` blocks plus `ceil(ce_len/2048)` for its continuation areas, from block 18 (ecma119.c:590); path table size = sum of `8 + LEN_DI + (LEN_DI & 1)` (root LEN_DI 1) (ecma119.c:637); each path table `ceil(size/2048)` blocks, L then M (ecma119.c:658); data start = max(32, end of tables); each file `ceil(size/2048)` blocks; volume space = data end; file length = (volume space + 150) * 2048.

Root records (offsets within block 18):

| Offset | Record | Length | System use |
|---|---|---|---|
| 0 | `.` | 132 | SP 7, PX 36, TF 26, CE 28 (block 19, offset 0, length 237) |
| 132 | `..` | 96 | PX, TF |
| 228 | `A.TXT;1` | 112 | PX, TF, NM `a.txt` (10) |
| 340 | `DIR1` | 110 | PX, TF, NM `dir1` (9), pad |
| 450 | `DIR2` | 110 | as above |
| 560 | zero | | |

`DIR1`/`DIR2`: `.` 96 at 0, `..` 96 at 96, `B.TXT;1`/`C.TXT;1` 112 at 192. Path table records: root (parent 1), `DIR1` (parent 1), `DIR2` (parent 1).

Dates are the files' mtimes (UTC) in records and TF; volume dates are the clock. The root's attributes follow the grafted `tree` directory or not: unobserved. PX uid/gid/mode are those of the disk files.

**Native variant** (`xorriso -outdev base.iso -map tree /`): level 3, directory names without dots, emulated TOC on, so the session starts at block 32 (libisoburn:libisoburn/isoburn.h:854, isoburn.c:383-393): system area 32-47, PVD 48, terminator 49, root 50, its CE 51, `DIR1` 52, `DIR2` 53, path tables 54/55, empty block 56, data 57-59 (all LBAs include the 32); then 150 blocks of padding plus alignment to a multiple of 32 (write_run.c:241-262). By that arithmetic the file is 224 blocks (458752 bytes); libisoburn also writes a copy of the volume descriptors at block 16. The exact length and the content of blocks 0-31 are unobserved.

## xorriso: descriptors and their defaults

Command: `xorriso -as mkisofs -V VOL -volset S -publisher P -p PREP -A APP -sysid SYS -copyright F -abstract F -biblio F -o o.iso tree`; native `-volid`, `-volset_id`, `-publisher`, `-preparer_id`, `-application_id`, `-system_id`, `-copyright_file`, `-abstract_file`, `-biblio_file`, `-volume_date`. Needs: nothing.

- Order from LBA 16 (writer creation order, one descriptor each): PVD, El Torito boot record (if booting), Joliet SVD (`-J`), enhanced descriptor (`-iso-level 4`), then one terminator (libisofs:libisofs/ecma119.c:3263-3300, 1855 `write_head_part1`, 1828). So the boot record is at 17, and Joliet moves to 18 when both are present. No partition descriptor writer exists.
- Defaults: volume id `ISOIMAGE` in all trees; volset, publisher, preparer, application and system ids empty (space padded) (libisoburn:xorriso/base_obj.c:189-205; passed at write_run.c:1310). Application use is set from the string `" "` (base_obj.c:202); the bytes written are unobserved.
- PVD: type 1, version 1, file structure version 1, set size 1, sequence 1, block size always 2048, root record 34 bytes (libisofs:libisofs/ecma119.c:958-1060). Volume space size = blocks of this session (ms_block not counted) (ecma119.c:1010-1015). No option gives another block size, a second PVD, optional path tables or a second terminator: those need field edits.
- Character rules: default relaxed volume attributes copy bytes after charset conversion; strict mode uses d-characters for volume and volset id, a-characters for the others, d-characters with separators for the file ids (ecma119.c:975-1006). `-compliance` sets these (see `xorriso:-compliance`).
- Dates: see `check: times and zone`. `--modification-date=YYYYMMDDhhmmsscc` (volume UUID) overwrites creation and modification with those digits, filled with `1` (ecma119.c:897-930).

## xorriso: path tables

Written always, one L and one M per tree, directly after that tree's directories (ecma119.c:658-700; joliet.c:809-820). No optional copies (the fields stay 0), no option changes this.

- Records in breadth-first order, children in the sorted order of the directory; root identifier one 00 byte, parent 1; XA length 0 (ecma119.c:1220-1326). Size = sum of `8 + LEN_DI + pad`; each table is padded to whole blocks.
- The parent number is a 16-bit write of an int with no check for more than 65535 directories (ecma119.c:1242-1250): the value truncates. Not observed.

## xorriso: Joliet tree

Command: `xorriso -as mkisofs -J [-joliet-long] [-joliet-utf16] -o o.iso tree`; native `-joliet on`, `-compliance joliet_long_names|joliet_long_paths|joliet_utf16` (libisoburn:xorriso/write_run.c:2723-2740). `-J`/`-joliet-long` in libisoburn:xorriso/emulators.c:2074-2085.

- SVD: type 2, version 1, escape `%/E` (always level 3), flags 0, own root and path tables; text fields UCS-2BE; volume id is the Joliet volume id cut to 16 characters (libisofs:libisofs/joliet.c:948-1010).
- Separate directory extents and path tables, after the plain tree's; file data extents are shared (both trees point at the same file source) (joliet.c:696-830, 1180-1215).
- Names (libisofs:libisofs/util.c:1215 `iso_j_file_id`, 1298 `iso_j_dir_id`): 64 characters of name plus extension (dot not counted), 103 with `joliet_long_names`; a too long extension is cut, not below 3. Control characters, `* / : ; ? \` become `_`. `;1` on files unless `omit_version`; no dot is added to a file without extension by default (`no_j_force_dots`). Directories cut at the same limit. Collisions are renumbered with digits (joliet.c:441 `mangle_single_dir`).
- Characters outside the BMP: UCS-2 by default, with a warning "not suitable for Joliet character set UCS-2" (joliet.c:33-85); `joliet_utf16` writes surrogate pairs. The default replacement bytes are unobserved.
- Path limit: parent path plus name above 240 bytes is left out of the Joliet tree with a message, unless `joliet_long_paths` (joliet.c:228-262).
- Symlinks and special files are omitted, with one note each kind (joliet.c:295-335). The boot catalog appears only with El Torito.
- No option writes level 1 or 2 escapes (`%/@`, `%/C`), a non-Joliet SVD or a Joliet version other than 1: field edits.

## xorriso: ISO 9660:1999 tree (enhanced descriptor)

Command: `xorriso -as mkisofs -iso-level 4 -o o.iso tree` (libisoburn:xorriso/emulators.c:1755-1770); native `-compliance iso_9660_1999` (write_run.c:2784-2789).

- EVD: type 2, version 2, file structure version 2, escape sequences zero, own root, directories and path tables; data extents shared (libisofs:libisofs/iso1999.c:775-860, 1036-1100).
- Names: the node name unmapped (charset converted), cut at 207 **bytes** (iso1999.c:36-75); no `;1`; sorted by `strcmp` (iso1999.c:303-330). Collisions of truncated names are renumbered, extension kept (iso1999.c:339-510).
- Path above 255 is left out unless `long_paths` (the default) (iso1999.c:193-210). Symlinks and special files are not representable (iso1999.c:213 `create_tree`). A file above 4 GiB needs level 3 (iso1999.c:126-140).
- Unlike the Joliet and primary writers it does not take part in `-partition_offset` (ecma119.c:1941-1945): the second descriptor set has no EVD.

## xorriso: file sections and shared extents

Command: `xorriso -as mkisofs -iso-level 3 -o o.iso tree` (native default level 3). Needs a file larger than FFFFFFFF bytes for more than one section.

- Sections: size above FFFFFFFF gives `ceil((size - FFFFFFFF) / FFFFF800) + 1` sections; each but the last is FFFFF800 bytes and contiguous; the last holds the rest, up to FFFFFFFF (libisofs:libisofs/filesrc.c:105-123, 312-337; ecma119.h:33,40). One record per section, all but the last with flag 0x80 (ecma119.c:807-831; joliet.c:883-911). Sizing for the other trees: joliet.c:722-727, iso1999.c:602-607. The level guard: iso1999.c:133 and the same test in the primary tree (ecma119_tree.c:242).
- A single-section file of 80000000 bytes or more needs no option. Sections cannot be sized otherwise, placed out of order, repeated or empty: field edits.
- Shared extents: sources are keyed by stream identity, `iso_stream_cmp_ino` (filesrc.c:52-67): hard links of one disk file, or one disk file grafted twice, give several records with one extent. Equal content in different files is not merged. Whether inode identity is compared depends on xorriso's disk inode setting (`-disk_dev_ino`, `--hardlinks` affects PX, not the merge): the exact condition is unobserved. Build: `ln a b` in the source tree.
- Empty files, symlinks and devices all get the one reserved zero block at the start of the data area (`empty_file_block`, ecma119.c:3517; filesrc.c:268-272). `-compliance old_empty` instead points at the terminator block (ecma119.c:3280).
- No interleave and no extended attribute records are written (XA length 0 in records); field edits.
- Data order changes only with sort weights (see `xorrisofs:--sort-weight`).

## xorriso: El Torito catalogs

Command (`-as mkisofs`): `-b boot.img -no-emul-boot -boot-load-size 4 [-boot-info-table] -c boot.cat -eltorito-alt-boot -e efi.img -no-emul-boot`; native `-boot_image any bin_path=/boot.img`, `cat_path=`, `platform_id=`, `emul_type=no_emulation|diskette|hard_disk`, `load_size=`, `load_seg=`, `id_string=`, `sel_crit=`, `-boot_image any next` (libisoburn:xorriso/opts_a_c.c:769, 840, 1112-1140, 1339-1360). Needs: the boot image inside the image tree (or an appended partition).

- Emulation: `-b` without `-no-emul-boot`/`-hard-disk-boot` is **floppy** emulation (libisoburn:xorriso/emulators.c:2845-2860). Floppy images must be exactly 1200, 1440 or 2880 KiB (media 1-3), sector count 1; hard disk needs a 55 AA MBR with one partition (libisofs:libisofs/eltorito.c:362-530). `-e` is platform EF, no emulation.
- Load size: default 4 sectors of 512 (base_obj.c:314). `-boot-load-size N` records N; `full` or platform EF uses the file size in 512-byte units (EF with `full`: whole 2048 blocks times 4). Above 65535: 0 for EF, else 65535 (libisoburn:xorriso/write_run.c:657-785; libisofs:libisofs/eltorito.c:908-938).
- Load segment 0 unless `-boot-load-seg`; boot indicator 88 (00 with `-no-boot`) (eltorito.c:949-952).
- Catalog: one 2048-byte block, a file in the data area; validation entry takes the **first** image's platform id and id string; default entry = first image. Consecutive images with equal platform and id string share one section header; header 90, the final one 91 (eltorito.c:889-906, 1018-1076). No extension entries (44), no padding records, at most one block.
- Catalog node: default `boot.cat` next to the first boot image (write_run.c:700-730); `-c PATH` overrides. It is in the trees unless hidden (`--boot-catalog-hide`, `-boot_image any cat_hidden=on`, write_run.c:1384). Its sort weight puts it first in the data area (write_run.c:749). Dates = image "now".
- `-boot-info-table` patches bytes 8-63 of the image: PVD LBA, file LBA, length, checksum from offset 64 (eltorito.c:1254-1297). A filtered image is refused (eltorito.c:1342 `iso_patch_eltoritos`).
- Boot record: type 0, version 1 at sector 17 of the session, catalog LBA little-endian (libisofs:libisofs/eltorito.c:1427 `eltorito_writer_write_vol_desc`).
- Hidden boot image: hide it (`-hide`): data written, no record (see hiding). `--interval:appended_partition_2:all::` as image path names an appended partition (no emulation only; sector count = blocks x 4, 0 or 65535 when too large) (eltorito.c:962-1002).
- At most 32 boot images (`Libisofs_max_boot_imageS`, libisofs:libisofs/eltorito.h:40), so the catalog never exceeds one block.

## xorriso: partition tables in the system area

Commands: `-as mkisofs -G sysarea.img` (generic 32 KiB system area), `-isohybrid-mbr isohdpfx.bin` (with `-b isolinux.bin -c boot.cat -no-emul-boot`), `--protective-msdos-label`, `-part_like_isohybrid`, `-isohybrid-gpt-basdat`, `-isohybrid-apm-hfsplus`, `-partition_offset 16`, `-append_partition 2 0xef efi.img`, `-appended_part_as_gpt`; native `-boot_image any partition_offset=16`, `-append_partition N TYPE FILE`. Needs: the external system area or boot files.

- Without any of these the 16 system blocks are zero.
- `-G` copies the file opaquely (32 KiB); MBR/GPT/APM entries are then added into it (libisofs:libisofs/system_area.c:2024-2262).
- `--protective-msdos-label`: one MBR entry, type CD from block 1 (bootable flag), or EE when GPT entries exist (system_area.c:318-365, 2145-2165).
- `partition_offset > 0` or appended partitions with no other layout: entry 1 is written by `iso_ensure_mbr_part_table`; with offset 0 it starts at block 0 with type 0x83; with appended GPT entry 1 is a protective EE (system_area.c:2235-2262).
- isohybrid needs a catalog and external system area, else `ISO_ISOLINUX_CANT_PATCH`; partition type 0x17, or 0x00 when GPT/APM, overridden by `-iso_mbr_part_type` (system_area.c:2170-2212).
- `partition_offset` (>= 16; libisoburn opts_a_c.c:1212-1222): a second set of PVD (and Joliet SVD) and terminator at block offset+16, whose LBAs are reduced by the offset and whose volume space size is smaller by it; a second set of directory records and path tables is written for it; data extents shared (ecma119.c:702-722, 1918-1972, 1492-1500). The ISO descriptor set at block 16 is unchanged. Minimum image start 32 + offset blocks (ecma119.c:1517).
- `-append_partition`: numbers 1-8, types `FAT12`/`FAT16`/`Linux`, hex or GUID; data after the ISO area, pre-padding for alignment, **volume space size stops at the alignment end, so the partition lies beyond it** (libisofs:libisofs/ecma119.c:3549, system_area.c:155-246). `-appended_part_as_gpt`/`_apm` put them in GPT/APM. MBR has 4 slots; overlaps give `ISO_BOOT_MBR_OVERLAP` (system_area.c:1452-1540). Appended partitions with MIPS/SUN system area are refused.

## xorriso: appended and new sessions

Native: `xorriso -dev image.iso -map new /new` (commits at the end), or `-indev old.iso -outdev new.iso`. `-as mkisofs`: `-M old.iso -C msc1,nwa -o add.iso tree` (libisoburn:xorriso/emulators.c:1725-1750, 1976-2004; `-C` alone or unusable text is refused). `-dev` and `-M` take `stdio:` addresses. Needs: an existing ISO image; for `-M -C` the sector numbers (msc1 of last session, next writable address).

- `-dev` on an existing image in a regular file (overwriteable medium) grows it: the new session is written at the next free address, and the first 64 KiB are overwritten with a copy of the new descriptor set, whose PVD gives the **full** volume size (block 0 to end of new session), plus the second set for a partition offset (libisofs:libisofs/ecma119.c:3579-3672). Fresh images start at 0, with emulated TOC: native first session at block 32 (libisoburn:libisoburn/isoburn.h:854, isoburn.c:380-393, 495-525); see `base: xorriso default`.
- The session start LBA is `ms_block` (isoburn.c:529); all extent and table addresses are absolute disc blocks. The new session has its own system area space, descriptors at ms_block+16, directories and path tables; files loaded from the old session keep their old sections and are not rewritten (`appendable`, filesrc.c:91-98). Changed files are written anew. A new session with a relocated superblock needs ms_block >= partition_offset + 32 (ecma119.c:3248).
- With `-outdev` different from `-indev` the whole tree is copied: no old extents.
- `-M -C` with `-o` writes only the session (not the old part); concatenate at nwa to form the disc. A session's PVD volume size counts that session only (ecma119.c:1010-1015). `-C` with `msc1` of an earlier session is allowed as given.
- Superblock "emulated TOC": multiple sessions are recorded by chained headers; `--no-emul-toc` or `-no_emul_toc` skips the start offset (emulators.c:1905; isoburn.c:499-512).
- Padding and alignment: 150 blocks after each session, plus rounding to 32 blocks on emulated-TOC media (write_run.c:225-285).
- Trees per session follow the current settings, not the old image: a session without `-J` omits Joliet. Loading keeps Rock Ridge and Joliet according to `-indev` detection; exact inheritance is unobserved.
- A second El Torito record per session: `-boot_image any keep|replay` or a new `bin_path`; `discard` drops it (opts_a_c.c:788-850).

## xorriso: hiding per tree

Commands: `-as mkisofs -hide GLOB` (ISO/Rock Ridge), `-hide-joliet GLOB`, `-hide-hfsplus GLOB`, `-hide-list`/`-hide-joliet-list FILE`; native `-hide on|iso_rr|joliet|hfsplus|off[:...] path...` (libisoburn:xorriso/misc_funct.c:1369-1392, emulators.c:1799-1822, opts_d_h.c:2881). Needs: nothing.

- `iso_rr` hides from the primary tree (with its Rock Ridge), `joliet` from Joliet; both bits keep the data written (`LIBISO_HIDE_BUT_WRITE`, iso_manip.c:2435-2447). The enhanced tree has its own flag `LIBISO_HIDE_ON_1999` (iso1999.c:193) which no xorriso mode sets, so hidden names still appear in an ISO 9660:1999 tree.
- Hence a disc with `-J -hide-joliet X` lists X in plain and not in Joliet, and `-hide X` the reverse. See also `xorrisofs:-hide`.

## xorriso: zisofs filters

Commands: native `-zisofs level=9:block_size=32k|64k|128k -set_filter_r --zisofs /` (before `-commit`); `-zisofs version_2=on|as_needed` (block sizes up to 1 MiB, default 128 KiB); `-as mkisofs -z` or `-zisofs by_magic=on` adds only the ZF entry to files that are already zisofs (mkzftree output) (libisoburn:xorriso/emulators.c:1886-1894, opts_p_z.c:2467, write_run.c:1047-1056). `--zisofs-version-2` recognises v2 by magic; `--zisofs2-susp-z2|zf` chooses the v2 entry signature. Needs: a xorriso built with zlib; Rock Ridge on.

- `-set_filter` skips files of 2048 bytes or less and removes the filter when the result is not smaller by at least one 2048-byte block (flag bit0, libisoburn:xorriso/filters.c:379-398; libisofs:libisofs/filters/zisofs.c:1492-1545). v1 refuses 4 GiB or more without version 2.
- v1 header 16 bytes: magic `37 E4 53 96 C9 DB D6 07`, size u32 LE, header_size/4 = 4, log2 block size, 2 zero; block pointers u32 LE, first = 16 + 4*n, n = ceil(size/block)+1. v2 header 24 bytes: magic `EF 22 55 A1 BC 1B 95 A0`, version 0, header_size/4 = 6, algorithm 1, log2, size u64 LE; u64 pointers (zisofs.c:618-720).
- A block of all zeros is stored with length 0 (equal pointers) (zisofs.c:745).
- ZF entry 16 bytes: `ZF`, version 1 with algorithm `pz`, header size/4, log2, size both-byte order u32; version 2 (`PZ`) has size u64 LE and signature `Z2` with susp_z2 (libisofs:libisofs/rockridge.c:979-1016).
- Limits: v1 block log2 15-17, v2 15-20 (zisofs.c:58-61); v2 also caps pointer totals (ISO_ZISOFS_MAX_BLOCKS 0x2000000, zisofs.c:69-77). A ZF entry goes only into the Rock Ridge tree; plain and Joliet records give the stored (compressed) size.
- Other block sizes, a wrong header, a disagreeing ZF or bad pointers cannot be produced: field edits.
