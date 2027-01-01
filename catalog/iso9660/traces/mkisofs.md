# Trace: mkisofs (schilytools 2024-03-21), genisoimage (cdrkit 1.1.11) where it differs

Areas `directory` and `rockridge`: the forms xorriso does not write or writes otherwise. Paths: `schilytools:mkisofs/…`,
`cdrkit:genisoimage/…`. Line numbers marked `~` are approximate. genisoimage is a fork of mkisofs: agreement is not a second
witness. Nothing here was run: an outcome "by the code" still needs a Phase 2 observation. xorriso's side is not traced here.

## names: levels

- Default level 1: 8.3 for files; directories get the same limits **and keep a dot** (`my.dir` -> `MY.DIR`); the dot logic is
  not skipped for directories. schilytools:mkisofs/name.c:105 iso9660_file_length.
- `-l` or `-iso-level 2|3`: before-dot limit 31, after-dot 30, whole name capped at 31; for a file the extension is taken out of
  the 31 (an extension longer than 16 gives 15 + extension). `;1` is extra. schilytools:mkisofs/name.c:~200 iso9660_file_length.
- File without extension gets `.` (`NAME.;1`); at full length one name character is dropped for it. `-d` omits the period, `-N`
  the `;1`. schilytools:mkisofs/name.c:~480 iso9660_file_length; mkisofs.c:1158, :1272.
- Lowercase is uppercased; a byte above 0x7F becomes `_` below level 4; `+ = % : , space " [ ] < > | ! $ & ' ( ) * ? @ \ ^ \` { }`
  and controls become `_`. **By default `#`, `-`, `~` also become `_`** (`iso_translate`=1; `-no-iso-translate` keeps them).
  schilytools:mkisofs/name.c:~340; mkisofs.c:258.
- A dot that is not the last becomes `_`; `.tar.gz` -> `.tgz`, `.ps.gz` -> `.psz` (without `-allow-multidot`). A leading dot
  becomes `_` (`.profile` -> `_PROFILE.;1`) unless `-allow-leading-dots`. schilytools:mkisofs/name.c:~290.
- Versions: on Unix `use_fileversion`=0, so every file is `;1`; `-use-fileversion` takes `;N` (digits, <= 32767) from the host
  name. schilytools:mkisofs/mkisofs.c:~263; name.c:~265.
- Collisions: names are cut (level 1: to 5 characters; else to namelen-3-extension) and get a base-36 counter `000`, `001`, …
  before the extension; `;1` is kept for files. schilytools:mkisofs/tree.c:~365-480 sort_n_finish.
- genisoimage: name.c differs only in cosmetics (cdrkit:genisoimage/name.c); level 3 does not turn on multi-extent files
  (cdrkit:genisoimage/genisoimage.c:~1395).

## names: relaxed

- `-max-iso9660-filenames`: namelen 37, implies full names and no version. schilytools:mkisofs/mkisofs.c:~2422.
- `-relaxed-filenames`: skips the punctuation table (only `/` -> `_`); `-allow-lowercase`; `-allow-multidot`;
  `-no-iso-translate`; each only warns below level 4. schilytools:mkisofs/mkisofs.c:~2545.
- `-U`: full names (31), no period forced, leading dots, no version, relaxed, lowercase, multidot. Still level 1 in the 8-bit
  test, so bytes above 0x7F stay `_`. schilytools:mkisofs/mkisofs.c:~2520.
- `-iso-level 4`: all of `-U`, namelen 207, **capped at 193 with Rock Ridge**, 8-bit bytes pass (non-iconv charsets convert),
  no relocation, an enhanced descriptor. schilytools:mkisofs/mkisofs.c:~2390, :~2768; iso9660.h:237-243.
- A directory record longer than 255 is fatal (`RR overflow`). schilytools:mkisofs/tree.c:~800 sort_n_finish.

## sorting

- Record order: `.`, `..`, then byte compare in which `;` sorts first, then `.`, then byte value (unsigned); a shorter name
  first. Two names that differ only after `;` compare equal (order unspecified). schilytools:mkisofs/write.c:706 compare_dirs.
- Two entries with one Rock Ridge name in a directory other than the relocation directory are fatal. Same place.
- `-sort file` weights only the order of file data, not of records. schilytools:mkisofs/write.c:~940 compare_sort.
- Directory extents and path-table-independent placement follow the subdirectory list, which is the host's `readdir` order
  (no sort in scan): with two sibling directories the extent order is `unobserved`. Path tables are sorted by (parent number,
  ISO name). schilytools:mkisofs/tree.c:1174 scan_directory_tree; write.c:328, :1774.

## sector ends and directory lengths

- A record is moved to the next sector when `offset_in_sector + LEN_DR >= 2048`: **mkisofs never ends a record exactly on a
  sector's last byte** (ISO9660-VAL-DIR-003 needs another writer or an edit). Same test in the size pass and the write pass.
  schilytools:mkisofs/tree.c:794 sort_n_finish; write.c:1608 generate_one_directory; cdrkit:genisoimage/tree.c:730.
- The tail is zero. Logical block size is always 2048 (ISO9660-VAL-DIR-004 not reachable). A directory's recorded length is rounded up to
  whole sectors. schilytools:mkisofs/write.c:1562 generate_one_directory, :1105 assign_file_addresses, :2061 pvd_write.
- LEN_DR = 33 + LEN_FI, padded to even, + system use, padded to even with a zero byte. schilytools:mkisofs/tree.c:~780.

## times and zone

- Record date = the file's mtime; `.` the directory's mtime; `..` the parent's; `rr_moved` the program's start time. Zone byte =
  (local - GMT) of that instant in 15-minute units (DST included), from `TZ` of the run; no range check. Year byte = tm_year
  (years since 1900), no clamp: pre-1970 and 2038+ go in as given (byte holds 1900-2155).
  schilytools:mkisofs/mkisofs.c:1889 iso9660_date; tree.c:~1960 insert_file_entry.
- genisoimage computes the same offset with its own arithmetic. cdrkit:genisoimage/genisoimage.c:1155 iso9660_date.
- No all-zero directory date is written by any path (by the code).

## hidden files

- `-hidden glob` / `-hidden-list`: sets File Flags bit 0 on the entry (matched by name or path, never `.`/`..`); a hidden
  directory gets 0x03. schilytools:mkisofs/tree.c:~1885, :~1960; cdrkit:genisoimage/tree.c:1812.
- `-hide glob`: the entry is left out of the ISO/Rock Ridge tree (a hidden directory's contents too); Joliet still has it.
  `-hide-joliet` alone turns Joliet on. `-m`/`-x` excludes from the image. schilytools:mkisofs/tree.c:~1871; mkisofs.c:~2736.
- Associated files (ISO9660-VAL-DIR-013/a removed case (an associated file with no ordinary ...)) arise only in Apple hybrid mode (out of scope); Record and Protection bits are never set.
  schilytools:mkisofs/write.c:~725; iso9660.h:264.

## SUSP entries and versions

- Entries written: SP, RR, NM, PX, PN, SL, TF, RE, PL, CL, ZF (`-z`), CE, ER (AA with Apple). No ES, PD, ST, SF. Every entry
  version 1. schilytools:mkisofs/rock.c:229 generate_xa_rr_attributes.
- SP (7 bytes, BE EF, LEN_SKP 0) only in the root `.`; under `-XA` LEN_SKP=14 and each record's area starts with the XA record.
  schilytools:mkisofs/rock.c:~320-335.
- ER: always `RRIP_1991A`, version 1 (the `IEEE_P1282` branch is `#else` of `#if 1`), 8+10+84+135 = **237 bytes**, in a sector of
  its own reached by a CE in the root `.` (offset 0, length 237). schilytools:mkisofs/mkisofs.c:3044; write.c:2555 ext_size;
  cdrkit:genisoimage/genisoimage.c:2921. **This contradicts stubs that say mkisofs writes IEEE_1282 (ISO9660-VAL-SUSP-003)**; it is the
  ISO9660-VAL-SUSP-001 form.
- RR flags entry in every record, `.`/`..` included: PX 01, PN 02, SL 04, NM 08, CL 10, PL 20, RE 40, TF 80 (CE not flagged).
  `.` and `..` carry **no NM** (ISO9660-VAL-RRNAME-007 is not mkisofs's). schilytools:mkisofs/rock.c:~345-400.
- Order in a record: [XA] [AA] [SP] RR NM… PX [PN] [SL…] TF [RE] [PL] [CL] [ZF]; CE wherever the space runs out, always the last
  entry of its area. schilytools:mkisofs/rock.c:229.

## RRIP entries: PX, PN, TF

- PX is **44 bytes by default** (RRIP 1.12 layout, under the 1991A identifier); 36 with `-rrip110`, or when inode caching is off
  (`-no-cache-inodes`, some platforms). genisoimage: always 36. schilytools:mkisofs/rock.c:~470; mkisofs.c:~2288;
  cdrkit:genisoimage/rock.c:55.
- Serial number = the entry's extent block; hard links share block and serial, with link count the number of records.
  Directory links = 2 + subdirectories. schilytools:mkisofs/inode.c:113 assign_inodes, :85 do_dir_nlink.
- **Empty files, devices, FIFOs and sockets get a made-up extent location counting down from 0xFFFFFFF0** (far beyond the
  volume), also used as serial. schilytools:mkisofs/inode.c:179; mkisofs.h:779. Symbolic links: data length 0, location not set
  by this step; its value and the serial are `unobserved`.
- PN: high = major, low = minor (ISO9660-VAL-RRATTR-008 form). schilytools:mkisofs/rock.c:~480.
- TF flags 0x0E: modify, access, attributes (7-byte, 26 bytes); no creation. `-long-rr-time`: 0x8E, 17-byte, offset computed the
  same way, hundredths from nanoseconds. schilytools:mkisofs/rock.c:724; mkisofs.c:1928 iso9660_ldate.
- `-r`: uid, gid 0 and rationalised modes. schilytools:mkisofs/mkisofs.c:~2460, :~2745.

## continuation areas: when and layout

- Record limit 254. Space counted against it: system use so far + the next entry + 28 (a CE, always reserved) + the header
  `max(70, pad(33 + len(ISO name)))`. So for a name of normal length **at most 184 bytes of system use stay in the record**,
  even when the header is short. schilytools:mkisofs/rock.c:~250-270 (currlen), MAYBE_ADD_CE_ENTRY.
- For an ordinary file with a short ISO name and NM length L: L <= 76 all in the record; 77-102 TF in the area; 103-146 PX and
  TF in the area; L >= 147 NM split: 146 bytes in the record (CONTINUE), the rest in a second NM in the area. NM pieces are at
  most 248. schilytools:mkisofs/rock.c:~345-400.
- Inside an area the limit is 2040 (2048 - 8); a further CE chains to the next area. schilytools:mkisofs/rock.c:127 add_CE_entry.
- Placement: a directory's areas are packed, in record order, each padded to even, into whole blocks **directly after that
  directory's extent**; an area that would cross **or exactly reach** a sector end starts the next one (CE offset non-zero for all
  but the first of a block). schilytools:mkisofs/write.c:328, :1562-1690; tree.c:~810.
- **Chains (by the code, likely a writer bug):** the first area is copied out before the CE inside it is patched, so a second
  level CE goes to disc with block 0, offset 0 and the right length. schilytools:mkisofs/write.c:~1650-1690;
  cdrkit:genisoimage/write.c:~1465-1490. So ISO9660-VAL-SUSP-009 is not buildable with these writers as a valid chain; `unobserved`.
- The root's ER area is not among these: it follows all directory trees.

## symbolic links

- SL comes after PX/PN and before TF; record data length 0. schilytools:mkisofs/rock.c:~495-720.
- Components: leading `/` = ROOT (0x08) length 0 (the target `/` is that alone); `.` = CURRENT, `..` = PARENT, length 0; `a//b` =
  an empty component with flags 0; a trailing slash adds one empty component. schilytools:mkisofs/rock.c:562-710.
- genisoimage: an empty middle component gets flag ROOT (0x08), and **a trailing slash is dropped**.
  cdrkit:genisoimage/rock.c:~530-575.
- Splitting is on by default: a component that does not fit, or is over 248, is cut into component records with the component
  CONTINUE flag; the SL entry gets SL CONTINUE when the target goes on in another entry (after a CE).
  `-no-split-symlink-components` keeps components whole; `-no-split-symlink-fields` reserves room for the whole SL first.
  schilytools:mkisofs/rock.c:~540-712; mkisofs.c:~265.
- **By the code, likely a writer bug:** an SL entry is closed only when the record or area is full, not at 255 bytes. In the
  record (limit ~184) this cannot happen; in a continuation area (2040) a long target can make one SL longer than 255, and its
  length byte is stored truncated (`Rock[lenpos] = lenval`). schilytools:mkisofs/rock.c:712. ISO9660-VAL-SYMLINK-006/ISO9660-VAL-SYMLINK-006 built with
  these writers must be checked byte by byte; `unobserved`.

## deep directories and relocation

- Root depth 0. A directory created inside a directory of depth > 6 (the 8th level below root) is moved, only with Rock Ridge.
  Without it the directory is skipped with a warning. No test on path length exists (ISO9660-VAL-RELOC-001 not written).
  schilytools:mkisofs/tree.c:~2125, :1483 insert_file_entry, :1145 dir_nesting_warn; mkisofs.c:247. `-D` or `-iso-level 4`
  disables (ISO9660-VAL-DIR-006; ISO9660-VAL-DIR-007 is not checked). mkisofs.c:~2336, :~2397.
- The relocation directory is `rr_moved` in the root (ISO `RR_MOVED`), mode dir 0555, 2 links plus subdirectories; absent from
  Joliet. `-hide-rr-moved`: `.rr_moved` (ISO `_RR_MOVE`, by the code). It is first in the root's subdirectory list, so moved
  directories lie at **lower blocks than their original parent** (ISO9660-VAL-DIR-009). schilytools:mkisofs/tree.c:846
  generate_reloc_directory.
- **mkisofs puts RE on `rr_moved`'s own record** (and on each moved directory), so a Rock Ridge reader that drops RE records does
  not list `rr_moved` at all. **genisoimage does not**: only the moved directories carry RE.
  schilytools:mkisofs/tree.c:911, :1440; cdrkit:genisoimage/tree.c:~843, :1975.
- Placeholder in the original parent: flags 0 (a file), data length 0, NM and PX of the real directory (PX mode still says
  directory), CL = moved directory's block. Moved directory's `..`: ISO location `rr_moved`, PL = original parent's block.
  schilytools:mkisofs/tree.c:1403 dup_relocated_dir, :1063 finish_cl_pl_entries, :932 attach_dot_entries.
- Several moved directories of one name: ISO names mangled `…000`, Rock Ridge names stay equal (allowed there only).
  schilytools:mkisofs/write.c:706 compare_dirs.
- A user directory named `rr_moved` in the root collides with the one mkisofs adds: by the code a fatal "same Rock Ridge name";
  `unobserved` (ISO9660-VAL-RELOC-004).

## base: mkisofs -R

Command: `mkisofs -R -o base.iso tree` (no other option; `MKISOFSRC`/`.mkisofsrc` absent). Tree, nested so that directory order
does not depend on `readdir`: `a.txt`, `d1/b.txt`, `d1/d2/c.txt`; each file 1 to 2048 bytes, no hard links.
Block = 2048 bytes. schilytools:mkisofs/mkisofs.c:~3395-3490 (fragment order), write.c:2466 endpad_size.

| Block | Content | Size |
|---|---|---|
| 0-15 | zero (system area) | 16 blocks |
| 16 | primary descriptor (volume space size = 180) | 1 |
| 17 | terminator | 1 |
| 18 | mkisofs version block (`MKI `, date, version, arguments) | 1 |
| 19-20 | L path table (30 bytes used) | 2 |
| 21-22 | M path table | 2 |
| 23 | root directory (498 bytes used) | 1 |
| 24 | `/D1` (464) | 1 |
| 25 | `/D1/D2` (346) | 1 |
| 26 | continuation area: ER, offset 0, length 237 | 1 |
| 27, 28, 29 | `a.txt`, `b.txt`, `c.txt` | 1 each |
| 30-179 | zero (150 blocks of padding; `-no-pad` removes) | 150 |

File length 180 x 2048 = 368640 bytes. No optional path tables, no Joliet, no checksums.

Formulas: path tables each `ceil(size/2048)` rounded up to even blocks, L at 19, M after it; root at 19 + 2·that; each
directory in preorder takes `ceil(len/2048)` blocks plus `ceil(ce_bytes/2048)`; then 1 ER block; then file data in order of the
directory records, a directory's own files before its subdirectories', `ceil(size/2048)` each (empty files none); then 150.
schilytools:mkisofs/mkisofs.c:~3384; write.c:328, :1105.

Path table records (number: LEN_DI, extent, parent): 1: 1 (byte 00), 23, 1; 2: `D1`, 24, 1; 3: `D2`, 25, 2. Offsets 0, 10, 20;
each 10 bytes.

Directory records (offset in the directory's block / LEN_DR):

| Directory | Record | Offset | LEN_DR | System use (offset in record) |
|---|---|---|---|---|
| root | `.` | 0 | 144 | SP 34, RR 41, PX 46, TF 90, CE 116 (block 26, offset 0, length 237) |
| root | `..` | 144 | 110 | RR 34, PX 39, TF 83; pad byte 109 |
| root | `A.TXT;1` | 254 | 126 | RR 40, NM 45 (`a.txt`), PX 55, TF 99; pad 125 |
| root | `D1` | 380 | 118 | RR 36, NM 41, PX 48, TF 92 |
| D1 | `.`, `..` | 0, 110 | 110 | RR 34, PX 39, TF 83 |
| D1 | `B.TXT;1` | 220 | 126 | as `A.TXT;1` (`b.txt`) |
| D1 | `D2` | 346 | 118 | as `D1` (`d2`) |
| D2 | `.`, `..` | 0, 110 | 110 | as above |
| D2 | `C.TXT;1` | 220 | 126 | as `A.TXT;1` |

PX (44 bytes): root `.`/`..` links 3, serial 23; `D1` records links 3, serial 24; `D2` records links 2, serial 25; files links 1,
serial = data block. TF flags 0x0E. RR flags: 0x81 on `.`/`..`, 0x89 on named records. Mode, uid, gid, times come from the source
tree. The offsets are computed from the code, not observed.

## descriptors: order, fields, version block

- Command: any `mkisofs -o img tree`. Sequence from sector 16: primary; boot record (El Torito, always sector 17 of the session);
  enhanced (`-iso-level 4`); Joliet (`-J`); terminator; then the `MKI ` version block (not a descriptor). So primary 16,
  boot 17, enhanced 18, Joliet 19, terminator 20 with all of them. schilytools:mkisofs/mkisofs.c:3408-3435.
- Primary: text fields space-padded; volume id `-V` (> 32 refused; no character check), `-volset`, `-publisher`, `-p` (> 128
  refused), `-A`, `-sysid` (> 32 refused), `-copyright` (> 37 refused). Block size 2048; no optional path tables; file structure
  version 1. Application-use area all spaces. schilytools:mkisofs/write.c:2061 pvd_write; mkisofs.c:~2300.
- Dates: creation and effective = start of the run (`-creation-date`, `-effective-date` override); modification = start of the
  run (`-modification-date`); expiration sixteen `0` and offset 0. schilytools:mkisofs/write.c:~2140; mkisofs.c:2107.
- Terminator: type 255, `CD001`, version 1, rest zero. schilytools:mkisofs/write.c:2223 evd_write.
- Version block: `MKI `, `ctime` date, version string, arguments; last three bytes a checksum of the primary descriptor (the
  inode-numbers signature `-M` looks for). schilytools:mkisofs/write.c:~2262 vers_write; multi.c:~1470 merge_isofs.
- genisoimage: same order and same version block. cdrkit:genisoimage/genisoimage.c:~3534; write.c:~2064.

## -iso-level 3 and 4: large files, sections

- Level 1 or 2: a file of size >= 0xFFFFFFFF is **ignored with a message** ("-iso-level 3 or more required"); no image error.
  schilytools:mkisofs/tree.c:~1668 insert_file_entry; mkisofs.h:404, mkisofs.c:249 maxnonlarge.
- Level 3 and 4 (`do_largefiles`): size <= 0xFFFFFFFE stays one record. Above that, sections of **0xFFFFF800** bytes while more
  than 0xFFFFFFFE remains, then the rest; Multi-extent (0x80) on all but the last; records have one name, in section order; the
  extents are contiguous (0x1FFFFF blocks each). A remainder of 1 to 0xFFFFFFFE bytes is possible, so a final section of 0 is
  not produced. schilytools:mkisofs/tree.c:~2384-2465; write.c:~1055-1200.
- `-hfs` turns large files off (limit 0x7FFFFFFF). schilytools:mkisofs/mkisofs.c:~2665.
- Level 4 also: enhanced descriptor = a byte copy of the primary with type 2, version 2, file structure version 2 (same root and
  path tables, ISO9660-VAL-ENHANCED-002, an unknown case); names up to 207 (193 with `-R`), no `;1`, no period, all characters; no
  relocation. See "names: relaxed". schilytools:mkisofs/write.c:2206 xpvd_write; mkisofs.c:~2388-2410.
- Command for a file in sections: `mkisofs -iso-level 3 -R -o img tree` with a file of 4 GiB or more.
- genisoimage: **`-iso-level 3` does nothing**; a file >= 0xFFFFFFFF aborts the run unless `-allow-limited-size`, and then the
  ISO 9660 size is wrong (size only representable in UDF). No sections are written for new files. cdrkit:genisoimage/tree.c:~1553;
  genisoimage.c:~1394, :2455. Level 4: enhanced descriptor as mkisofs; relocation depth 32767. genisoimage.c:~1399.

## -J and -joliet-long

- `-J`: Joliet descriptor (type 2, version 1, fsv 1), escape `%/E` (`-ucs-level 1|2|3` gives `%/@`, `%/C`, `%/E`); own L and M
  path tables and directory extents; files share the primary extents. Text fields are the primary ones converted to UCS-2BE
  (16 characters of a 32-byte field; the 37-byte fields end in one 00). schilytools:mkisofs/joliet.c:454 get_joliet_vol_desc,
  :247 convert_to_unicode, :99 ucs_codes; mkisofs.c:175.
- **No `;1` and no added period in Joliet identifiers**: the name is the source name converted (the `;1` is only in the primary
  name). `.`/`..` are the bytes 00, 01. Record length 33 + 2n + 1. This contradicts ISO9660-VAL-JOLIET-001 as far as mkisofs is named
  there; `unobserved` until Phase 2. schilytools:mkisofs/joliet.c:~860-950 generate_one_joliet_directory;
  cdrkit:genisoimage/joliet.c:~825-900.
- Forbidden: controls, 0x7F, `* / : ; ? \` become `_`. schilytools:mkisofs/joliet.c:~330-350.
- Limit: 64 characters (`-J`), 103 (`-joliet-long`, implies `-J`); files and directories; a longer name is **cut at the end**
  (extension lost) without a message. Two names equal in the first `jlen` **source bytes** (`strncmp`, so bytes, not
  characters: non-ASCII UTF-8 names can collide falsely) end the run, "Joliet tree sort failed"; the message suggests
  `-joliet-long` above 64. A single over-long name is cut silently. schilytools:mkisofs/joliet.c:389 joliet_strlen, :~1150
  joliet_compare_dirs, :~1305; mkisofs.c:~2414, :3351; cdrkit:genisoimage/joliet.c:~1153.
- No Joliet depth or path length limit and no relocation: relocated directories are listed at their real place.
  schilytools:mkisofs/joliet.c:~848.
- Characters outside the Basic Plane: not surrogate pairs by this conversion; the exact result is `unobserved` (ISO9660-VAL-JOLIET-005).
  A code page that is multibyte goes through iconv; which bytes a bad sequence gives is `unobserved`.
- Order in the image: primary path tables, Joliet path tables, primary directories, Joliet directories, ER, file data.
  schilytools:mkisofs/mkisofs.c:~3462-3483. With `-J -R`, the base table below moves: each of the Joliet path tables (2 blocks)
  and each Joliet directory (rounded-up length) adds blocks, the Joliet descriptor adds 1.

## El Torito: -b, -c, emulation options

- Command: `mkisofs -b boot.img [-c boot.catalog] [-no-emul-boot | -hard-disk-boot] [-boot-load-seg N] [-boot-load-size N]
  [-boot-info-table] [-no-boot] -o img tree`. `-b` is a path **inside the tree**; missing is fatal.
  schilytools:mkisofs/eltorito.c fill_boot_desc; mkisofs.c:416-550.
- Catalog: a file of 2048 bytes added to the tree, default name `boot.catalog` (`-c`, may contain a directory that exists),
  mode 0444 under Rock Ridge, listed in plain and Joliet trees unless hidden (`-hide`, `-hide-joliet`, both). A host file of
  that path is excluded. schilytools:mkisofs/eltorito.c init_boot_catalog, insert_boot_cat; defaults.h:23.
- Boot record: type 0, `CD001`, version 1, `EL TORITO SPECIFICATION`, catalog block at offset 71. schilytools:mkisofs/eltorito.c
  get_torito_desc.
- Data order: `-b` turns sorting on; the catalog (weight parent+2) comes first, then boot images (weight 1), then other files;
  higher weight first, ties by previous block. schilytools:mkisofs/eltorito.c:~86; write.c:941 compare_sort.
- Validation entry: 01, platform of the first entry (0 by default), ID = first 23 bytes of `-publisher` (else zero), checksum
  making the 16-bit sum 0, 55 AA. schilytools:mkisofs/eltorito.c get_torito_desc.
- Default entry: 88 (`-no-boot`: 00), media, load segment (default 0), system type, sector count, Load RBA; selection criteria
  zero. schilytools:mkisofs/eltorito.c fill_boot_desc.
- Sector count: `-boot-load-size` (0 to 0xFFFF, else refused), else ceil(size/2048)*4; stored in 16 bits, **larger values
  truncate** (files of 32 MiB and more). schilytools:mkisofs/eltorito.c fill_boot_desc; mkisofs.c:485 get_boot_size.
- Media: `-no-emul-boot` 0; `-hard-disk-boot` 4: reads the MBR, more than one partition or none is fatal, a bad signature,
  inactive partition, odd start or geometry only warn; system type = partition type, count 1. Neither: floppy by the count
  (2400 -> 1, 2880 -> 2, 5760 -> 3, else fatal "not an allowable size"), count 1; because `-boot-load-size` replaces the count,
  it also decides the floppy type. Reserved media types and media bits 4-7 are never written. Same place.
- `-boot-info-table` **rewrites the source file on disk**: at offset 8 the primary descriptor block (session start + 16), file
  block, file length, sum of the 32-bit words from offset 64 (the rest of the 56-byte table zero). Build from a copy. Same place.
- genisoimage: same fields. cdrkit:genisoimage/eltorito.c:~320-600.

## El Torito: -eltorito-alt-boot, -eltorito-platform

- Command: `mkisofs -b isolinux.bin -no-emul-boot -eltorito-alt-boot -eltorito-platform efi -b efi.img -no-emul-boot -o img tree`.
  Platform names `x86`, `PPC`, `Mac`, `efi` (0xEF) or a number < 256; a different platform given after a `-b` starts a new
  entry by itself. schilytools:mkisofs/mkisofs.c:504 get_boot_platid; iso9660.h:49-53.
- Layout: validation (0), default entry (32), then the **second entry always gets a section header** (90) before it, whatever its
  platform. A later entry gets its own header only if its platform **differs from the default entry's**; otherwise it is counted
  under the previous header. The last header gets 91; header count at offset 2, ID string empty. `ELTORITO_SECTION_HEADER` is
  never set. schilytools:mkisofs/eltorito.c:~335-395 get_torito_desc; mkisofs.h:322.
- An entry **without** its own `-eltorito-platform` gets the default entry's platform, not the previous entry's. Same place.
- **By the code, likely a writer bug:** default x86, then EFI, then x86: the third entry is counted in the EFI section
  (ISO9660-VAL-ELTORITO-016/ISO9660-VAL-ELTORITO-014); `unobserved`. Default x86, EFI, EFI gives two EFI headers of one entry each, not one of two.
  A header with several entries (ISO9660-VAL-ELTORITO-016) comes from three or more entries of the default platform
  (`-b a -eltorito-alt-boot -b b -eltorito-alt-boot -b c`: one header, 2 entries).
- All entries and headers must fit one sector (offset < 2016), else "Too many El Torito boot entries": no catalog over 64
  records (ISO9660-VAL-ELTORITO-019 not buildable), no extensions, no section entry with media bit 5. Same place.
- genisoimage (1.1.11): **no `-eltorito-platform`, no section headers at all**: validation platform 0, then each
  `-eltorito-alt-boot` entry is written directly after the default entry (not what the specification describes; a reader that
  follows headers sees one entry). Up to 63 entries. cdrkit:genisoimage/eltorito.c:~320-370.

## sessions: -M -C

- Command: `mkisofs -R [-J] -C <first>,<next> -M <old image or device> -o s2.iso newtree`, `<first>,<next>` as
  `cdrecord -msinfo` prints (previous session's start, next writable sector). `-M` without `-C` is fatal ("Must specify -C if
  -M is used"); `-C` without `-M` warns and writes a fresh tree at the offset. schilytools:mkisofs/mkisofs.c:~2968;
  multi.c:1751 get_session_start.
- Reads the primary descriptor searching from `<first>` for up to 100 sectors (0 finds sector 16); refuses block size other
  than 2048 or volume set size other than 1. Only the **primary tree** (with its Rock Ridge) is read, never the old Joliet tree.
  schilytools:mkisofs/multi.c:1401 merge_isofs.
- Output holds only the new session, `<next>` onward: 16 zero sectors, descriptors at `<next>`+16, all locations absolute.
  **Volume space size = sectors of this session only** (ISO9660-VAL-SESSION-001), padding of 150 included. The disc image is
  old image, zero fill to `<next>`, then the output. schilytools:mkisofs/write.c:~2105 pvd_write, :2597 startpad_write.
- Directories are written anew. A file with the same name, size, 7-byte date (and Rock Ridge dates) keeps the old extent
  (ISO9660-VAL-SESSION-001); a changed one is written again. Old files not in the new tree **stay** (no deletion by -M).
  schilytools:mkisofs/multi.c:1147 check_prev_session, :1490 merge_remaining_entries.
- Joliet: built from the merged tree only when `-J` is given this time; without it the new session has no Joliet
  (ISO9660-VAL-SESSION-005). Without `-R` this time the result is `unobserved`.
- `-b` this time writes a boot record at `<next>`+17 and a new catalog (ISO9660-VAL-SESSION-006); without `-b` there is none.
- A level-3 multi-extent file of the old session keeps its sections. schilytools:mkisofs/multi.c:1293 copy_mult_extent.
- genisoimage: same options. cdrkit:genisoimage/multi.c (not compared line by line: `unobserved` for differences).

## -hide, -hide-joliet, -hidden

- `-hide glob` matches the entry name or the source path: not recorded in the primary/Rock Ridge tree (with its subtree); Joliet
  still lists it. `-hide-joliet glob` the reverse and turns `-J` on. Both: in neither tree, **but the file data is still
  written**. `-hidden` only sets flag bit 0 (see "hidden files"). schilytools:mkisofs/tree.c:1871-1905; mkisofs.c:~2736;
  write.c:~860.
- Commands: `mkisofs -J -hide secret.txt -o img tree` (Joliet only), `mkisofs -J -hide-joliet secret.txt -o img tree`
  (primary only). Root empty of files (ISO9660-VAL-VD-008): `mkisofs -J -R -hide '*' -o img tree` (by the code: `.`/`..` are exempt).
- genisoimage: same options. cdrkit:genisoimage/genisoimage.c:2142, :2154; tree.c:~1812.

## -z (zisofs)

- Command: `mkisofs -R -z -o img ztree`, `ztree` made with `mkzftree` (mkisofs does not compress). A regular file whose first
  bytes are the version 1 magic 37 E4 53 96 C9 DB D6 07 (and at least 16 bytes) gets `ZF`; the data is stored unchanged. No
  check of pointers, header size or block size. schilytools:mkisofs/rock.c:805-875.
- `ZF`: length 16, version 1, `pz`, header size/4 (header byte 12), log2 block size (byte 13), uncompressed size both-endian
  (header bytes 8-11). schilytools:mkisofs/rock.c:~855.
- Without `-R` only a warning, no `ZF`. Version 2 (zisofs2) files are not recognised. Joliet and the primary record show the
  stored length and bytes. schilytools:mkisofs/mkisofs.c:2789.
- A file that merely starts with the magic gets `ZF` under `-z` (ISO9660-VAL-ZISOFS-005 is built without `-z`).
- genisoimage: same detection and entry. cdrkit:genisoimage/rock.c:~730-800.
