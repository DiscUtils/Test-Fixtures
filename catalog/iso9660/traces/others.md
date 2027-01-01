# Other writers and readers: bsdtar, makefs; libarchive, NetBSD cd9660, libisofs

Tags as in `sources.json`. Read from the code only; nothing was run. Path prefixes: `LW` = libarchive:libarchive/archive_write_set_format_iso9660.c,
`LR` = libarchive:libarchive/archive_read_support_format_iso9660.c, `MK` = src:usr.sbin/makefs/cd9660.c, `MR` = src:usr.sbin/makefs/cd9660/iso9660_rrip.c,
`NB` = src:sys/fs/cd9660/cd9660_rrip.c, `IF` = libisofs:libisofs/fs_image.c, `IR` = libisofs:libisofs/rockridge_read.c.
Statements about xorriso and mkisofs are comparisons with what the dups stubs say, not traced here.

## bsdtar:rockridge

- Rock Ridge is on by default as `rockridge=useful` (LW:642 OPT_RR_DEFAULT). `useful` changes PX mode: all read bits set, exec bits set if any was set
  (on Windows and Cygwin builds always), write bits and set-uid/set-gid/sticky cleared; uid and gid are kept (LW:2976 set_directory_record_rr).
  `rockridge=strict` keeps the mode; `!rockridge` disables.
- ER is `RRIP_1991A` (LW:100), yet PX is the 44-byte form with a serial number (LW:2944). The ER sits in its own block after the directories, reached by a CE
  from the root's `.` (LW:1977, LW:3420).
- Every record carries an `RR` flags entry (LW:2884). Order: SP (root `.` only), RR, NM, PX, SL, TF, RE, PL, CL, PN, ZF, CE (LW:2800-3430).

## bsdtar:names

- Every ordinary record gets NM, also when the name equals the ISO identifier (LW:2898). `.` and `..` get no NM (no CURRENT or PARENT flag).
- A long name is cut into as many NM pieces as the remaining space of each area gives, all but the last with CONTINUE (LW:2933).

## bsdtar:attributes

- PX serial number is the extent location of the file (of the hard link target, or of the directory) (LW:3001).
- TF, 7-byte form: modify, access, attributes, each only if set on the entry (LW:3203). `COMPAT_MKISOFS` is defined (LW:69), so no creation stamp.
- PN: high = `rdev >> 32`, low = the low 32 bits of the host `dev_t` (LW:3360-3384). On a host with a packed 32-bit number this is the "whole number in low" form
  (as libisofs), in that host's bit layout.
- Symbolic links and empty files get negative extent numbers (0xFFFFFFF0 downwards), one each (LW:5439 `symlocation`).

## bsdtar:symlinks

- ROOT only as first component; `.` and `..` become CURRENT and PARENT; a doubled or trailing slash gives an empty component with flags 0, as mkisofs does (LW:3013-3200).
- Split over SL entries: when space runs out the last component is flagged CONTINUE even if the cut falls exactly at a component boundary (LW:3162); the
  next SL then starts by consuming the `/` (LW:3137), so a reader would join the two names without a separator. Code reading only: `unobserved`.

## bsdtar:relocation

- Moves directories below level 8 (children of level-8 directories) to `rr_moved` in the root, placed first; an existing user `rr_moved` is reused, and it is
  fatal if that name is not a directory (LW:6782 isoent_rr_move). Identifiers are kept, not renumbered.
- The original place keeps a file record (`curent->dir = 0`, LW:6774) with CL; the moved directory carries RE; its `..` carries PL (LW:2827-2866).
- `rr_moved` itself also carries an RE flag bit in the `RR` entry and an `RE` entry (mkisofs compatibility, LW:2861).

## makefs:rockridge

- Off unless `-o rockridge` (or `-R`) (MK:216, MK:289). ER is `IEEE_P1282`, extension version 1 (src:usr.sbin/makefs/cd9660/iso9660_rrip.h:88, MR:373).
- SP has LEN_SKP 0 and goes only in the root's `.` (MR cd9660_susp_initialize_node). No `RR` entry. PX is 36 bytes in the pinned source; the makefs package of Ubuntu, the one on the build host, writes 44 bytes with a serial number, the same for hard links (observed).
- Order in a record: PX, TF, SL, PN, then NM, CL, RE (MR:327, MR:373). CE splits an entry list that does not fit (MR:205).
- `.` carries PX only (root: SP, ER, PX); `..` carries PX and, in a moved directory, PL (MR:373-412). Neither has TF or NM, unlike xorriso and mkisofs.

## makefs:names

- NM only when the name differs from the ISO identifier (MR:429), as raw bytes, in pieces of 249 with CONTINUE (MR:750).

## makefs:attributes

- **TF order bug**: flags are modify|access|attributes, but the stamps written are atime, mtime, ctime in that order (MR:688 cd9660node_rrip_tf).
  A reader takes atime as the modification time and mtime as the access time. The directory record date is mtime or the `-o` timestamp (MK cd9660_translate_node).
- PN: high = `st_rdev >> 32`, low = the rest (MR:655): for a 32-bit NetBSD `dev_t`, high 0 and low in NetBSD's packing (major bits 8-19, minor bits 0-7 and
  20-31). Linux reads `low >> 8` as major, so a minor above 255 comes out wrong.

## makefs:symlinks

- The record's Data Length is the link's `st_size` (target length), written before the node length is zeroed (MK:856); xorriso and mkisofs write 0.
  The extent location is that of no data of its own (libarchive's reader notes it equals the next file's, LR:2039-2050).
- SL: trailing and doubled slashes are dropped, no empty component (MR:507 cd9660_createSL).
- A `.` followed by `/` or end is taken as CURRENT even at the end of a name (`foo.`), and `..` likewise as PARENT (`a..`). A component starting `..x`
  never advances the pointer (endless loop) (MR:545). Code reading only: `unobserved`.
- A component that brings the entry to 249 bytes is split, with CONTINUE on component and entry (MR:565).

## makefs:relocation

- With Rock Ridge, the directory met at level 8 is itself moved (root is level 1), even if empty; `-o allow-deep-trees` does not stop it (MK:1422).
  libarchive instead moves the children of level 8.
- The relocation directory has identifier `RR_MOVED` and NM `.rr_moved` (MK:1269, MR:421). The moved directory is renamed to an 8-digit number
  `00000001` (MK:1301); it gets NM with its real name (name differs) and RE. Its original place gets a virtual file with CL (MK:1269, MK:1976).
  Whether that placeholder has PX and TF: `unobserved`. Permissions of the old directory are not carried to the placeholder (code TODO).

## readers: detection without SP (ISO9660-VAL-SUSP-020, ISO9660-VAL-SUSP-020)

- libarchive: SP must be at offset 0 of the root's `.`; otherwise Rock Ridge is switched off (LR:2007-2054). Plain or Joliet names.
- NetBSD: SP at system use offset 0 (or a second try), else `NORRIP` (NB:688-701, src:sys/fs/cd9660/cd9660_vfsops.c:472). Joliet or plain names.
- libisofs: first entry must be SP, else "SUSP/RR is not being used" (IF:2507 read_root_susp_entries).
- Linux (stubs): parses the entries anyway.

disagree: Linux applies NM, PX, SL without SP; libarchive, NetBSD and libisofs ignore them all

## readers: SP present, no ER (ISO9660-VAL-SUSP-022, ISO9660-VAL-SUSP-022)

- libarchive: never looks at ER; Rock Ridge is used, and preferred over Joliet once any RR entry is seen in the root's `.` (LR:1155 choose_volume).
- NetBSD: insists on an ER (`IEEE_1282`, `IEEE_P1282`, `RRIP_1991A`, version 1), else `NORRIP` (NB:688-707); then Joliet if present.
- libisofs: the RR version comes only from ER, so without it RR is off (IF:2507, IF:3225); then Joliet, ISO 9660:1999 or plain.
- Linux: applies RR entries, but `s_rock` becomes 1 only at ER, so a Joliet tree wins (linux:fs/isofs/rock.c:381, fs/isofs/inode.c:908).

disagree: with Joliet, Linux, NetBSD and libisofs show Joliet, libarchive shows Rock Ridge; without Joliet, Linux and libarchive show Rock Ridge, NetBSD and libisofs the plain names

## readers: XA prefix before SP (ISO9660-VAL-SUSP-002, ISO9660-VAL-SUSP-002; not [document], Linux-only answer looks doubtful)

- NetBSD retries at offset **15** of the system use area (`rr_skip0 = 15`, NB:697), but the XA record is 14 bytes, so SP at offset 14 is missed. `unobserved`.
- libarchive (LR:2007) and libisofs (IR:90 susp_iter_next, first call) look at offset 0 only.

disagree: Linux finds Rock Ridge on XA discs (stubs); by this reading libarchive, NetBSD and libisofs do not

## readers: record without PX (ISO9660-INV-RRATTR-004)

- libarchive: mode from the directory flag, 0700 for a directory, 0400 for a file, uid/gid 0 (LR:1975). But a non-`.` record with **no SUSP entry at all** in a
  tree with SP fails: "none found" is returned as a warning (LR:2351), parse_file_info treats it as an error (LR:2035), and the read becomes fatal.
- NetBSD: prints "RRIP without PX field?", mode r-x for all, uid/gid 0 (NB:101, src:sys/fs/cd9660/cd9660_node.c:147).
- libisofs: mode is preset to the type only, so it is never 0 and the "PX not present" message never fires: permissions 000, uid/gid 0 (IF:1588).
- Linux: default r-x, uid/gid 0 unless mount options (linux:fs/isofs/inode.c:1323).

disagree: Linux and NetBSD r-x for all; libarchive 0700/0400 (and fatal with an empty system use area); libisofs 000

## readers: directory attributes, `.` versus parent record (ISO9660-VAL-RRATTR-003)

- libarchive: skips `.` and `..` (LR read_children); a subdirectory's attributes are those of its record in the parent; only the root uses `.`.
- NetBSD: a directory's inode number is its extent, so the vnode is loaded from the `.` record (node.c:328 isodirino; vfsops cd9660_loadvnode).
- libisofs: read_dir skips `.` and `..` and builds each child from the parent's record (IF:666 read_dir); the root comes from `.`.

disagree: Linux (stub) and NetBSD take `.`; libarchive and libisofs take the parent's record (root: `.`)

## readers: PN with high 0 and low above 255 (ISO9660-VAL-RRATTR-009, ISO9660-VAL-RRATTR-016)

- libarchive: `rdev = high<<32 | low`, passed unchanged as `dev_t` (LR PN case, LR:1372). Major and minor are then whatever the host's macros give.
- libisofs: the same (IR:491 read_rr_PN).
- NetBSD: high 0 gives `makedev(major(low), minor(low))`, NetBSD packing; otherwise `makedev(high, minor(low))` (NB:410).
- Linux: high 0 and low above 255 gives (low>>8, low&0xff) (linux:fs/isofs/rock.c:405-420).
- Split form (high = major, mkisofs): libarchive and libisofs on a glibc host would read high from bits 32+ and report major 0 (host arithmetic, `unobserved`).
  NetBSD's `minor(low)` keeps only low bits 0-7 and 20-31, so a split minor such as 300 becomes 44.

agreed: (major = low>>8, minor = low&0xff) for high 0 and low below 2^20

## readers: SL component with VOLROOT or HOST (ISO9660-INV-RRLINK-002, a removed case (SL components with the VOLROOT (0x10) ...))

- libarchive: 0x10 empties the target so far and writes `ROOT`; 0x20 appends `hostname`; other values end the parse of that SL (LR:2667).
- NetBSD: 0x10 replaces the target so far with the mount point path; 0x20 inserts the machine's host name; other values: readlink error (NB:114).
- libisofs: unsupported component, `ISO_UNSUPPORTED_RR` (IR:437): the message is reported and the target stays as far as it got; with nothing before it,
  "Link without destination" rejects the node (IF:2173), and a failing node fails the directory read.
- Linux: prints "Symlink component flag not implemented" and adds no text (linux:fs/isofs/rock.c:659); the separator logic still runs.

disagree: Linux adds nothing; libarchive `ROOT`/`hostname`; NetBSD mount point / host name; libisofs partial target or error

## readers: NM with the HOST flag on an ordinary record (ISO9660-INV-RRNAME-002)

- libarchive: empties the name before looking at the flags, then ignores an unknown value: the name is **empty**, not the ISO identifier (LR:2527).
- NetBSD: the name becomes the machine's host name (NB:225).
- libisofs: looks only at bit 0 (CONTINUE), so the bytes are used as the name (IR:336 read_rr_NM).
- Linux: "Unsupported NM flag settings", piece skipped, plain name (linux:fs/isofs/rock.c:277).

disagree: Linux plain name; libarchive empty name; NetBSD host name; libisofs the NM bytes

## readers: NM total above 255 bytes (ISO9660-VAL-RRNAME-009)

- libarchive: concatenates all pieces, no limit (LR:2527).
- NetBSD: a piece that would pass 255 discards what was gathered and the piece; later pieces append to an empty buffer. If the overflow is at the last
  piece, the ISO identifier is used; otherwise the name is the tail pieces (NB:274, NB:292).
- libisofs: concatenates (gives up above 4095), then truncates to 255 with its default mode 1, which appends an MD5 suffix (IF:1747, IF:2105, libisofs:libisofs/image.c:209).
- Linux: keeps the whole pieces that fit.

disagree: Linux whole pieces; libarchive full name; NetBSD ISO identifier or tail; libisofs truncated with hash

## readers: non-ASCII NM bytes (ISO9660-VAL-RRNAME-005)

- libarchive: bytes copied into the pathname (LR:2527). NetBSD: bytes copied, no conversion (NB:282).
- libisofs: converted only if the chosen input charset differs from the local one; by default they are equal (IF after the SUSP loop, `strconv`).

agreed: the raw bytes, as Linux does (libisofs may convert if an input charset is set)

## readers: relocated directory and rr_moved (ISO9660-VAL-RELOC-003, ISO9660-VAL-RELOC-004)

- libarchive: only a root directory named `rr_moved` or `.rr_moved` counts (LR:2066). It is hidden if it holds only RE entries, else listed with the rest
  (LR:2879, LR:2959). An RE record anywhere else, including a relocation directory with another name or the root, is fatal "Invalid Rockridge RE" (LR:2080).
  A CL with no matching RE, or RE plus CL, also fails.
- NetBSD: RE gives an empty name, so readdir omits the entry (NB:333); `rr_moved` is listed, empty.
- libisofs: RE records are skipped (IF:1814); `rr_moved` is listed, empty; any name of the relocation directory works.

disagree: Linux, NetBSD and libisofs list `rr_moved` empty; libarchive hides it (and rejects other relocation directory names)

## readers: SF sparse-file entry (ISO9660-VAL-RRATTR-015)

- libarchive and NetBSD: no SF handler, ignored (LR:2185 parse_rockridge; NB tables :582-681).
- libisofs: "Sparse files not supported", and it **stops reading that record's entries**: what follows SF (NM, PX, ...) is lost (IF:1853); xorriso then refuses the whole image (observed).

disagree: Linux, libarchive and NetBSD ignore it; libisofs reports it and xorriso refuses the image

## readers: 31 continuation areas (ISO9660-VAL-SUSP-011)

- libarchive: no hop limit; each area must lie after the previous read position (LR:2357 register_CE). NetBSD: no hop limit (NB:491; a loop never ends).
- libisofs: limit 100000 hops, 1 MiB per area (IR:84).

agreed: all follow 31 hops (libarchive only if the chain goes forward on the disc)

## readers: continuation area before its directory (ISO9660-VAL-SUSP-012)

- libarchive: a CE block before the current position (or, for a file, not before the file's data) is fatal "Invalid parameter in SUSP CE extension"
  (LR:2357). The root's `.` CE is subject to the same test.
- NetBSD reads any block within the volume, if offset plus length fits one block (NB:553). libisofs reads any block in range (IR:90).

disagree: Linux, NetBSD and libisofs read it; libarchive fails the whole image

# The areas volume, file, joliet, eltorito, session, tree, zisofs

More prefixes: `Z` = libisofs:libisofs/filters/zisofs.c, `MB` = src:usr.sbin/makefs/cd9660/cd9660_eltorito.c,
`NV` = src:sys/fs/cd9660/cd9660_vfsops.c, `NN` = src:sys/fs/cd9660/cd9660_node.c. `IF` also holds libisofs's El Torito reader.
libisofs below is the library's import; what xorriso adds (session choice, messages) is not traced.

## writers: volume, file and tree forms (bsdtar, makefs)

- bsdtar writes Joliet and Rock Ridge by default; `joliet=long` allows 103 characters; `!joliet` disables (LW:1436).
- bsdtar `iso-level=4` writes an enhanced descriptor (type 2, version 2) that shares the primary tree; descriptor order is PVD, boot record, EVD, Joliet,
  terminator (LW:2012-2042, LW:3856). A route to ISO9660-VAL-ENHANCED-002 and, with the default Joliet, to a Joliet-plus-enhanced disc (ISO9660-VAL-VD-003).
- bsdtar multi-section files: only with `iso-level` 3 or 4, else a file of 4 GiB or more is skipped with a warning (LW:1547); sections of 4 GiB - 2048
  (LW:1727).
- makefs writes 2048-byte blocks only (src:usr.sbin/makefs/cd9660.c:687), no Joliet (a TODO stub, src:usr.sbin/makefs/cd9660.c:1756). No enhanced
  descriptor, multi-section or zisofs code seen (search of cd9660.c and cd9660.h only).

## writers: El Torito (bsdtar)

- Options `boot=<path in the archive>`, `boot-catalog=<name>` (default `boot.catalog`), `boot-type=no-emulation|fd|hard-disk`, `boot-load-seg=<hex>`,
  `boot-load-size=1..65535`, `boot-info-table` (LW:1293-1370).
- One default entry only, platform 0 always, no sections; validation ID string from the publisher option; indicator 88; system type always 0, also for
  hard disk (LW:7277, LW:7313 make_boot_catalog).
- Auto type: a file of exactly 1.2, 1.44 or 2.88 MB is that floppy, anything else no-emulation; `fd` takes the smallest floppy that holds the file and
  fails above 2.88 MB (LW:7227-7270). Sector count: `boot-load-size` (default 4) for no-emulation, else 1; load segment only for no-emulation.
- The catalog is a file of the tree (2048 bytes) (LW:7173).

## writers: El Torito (makefs)

- `-o bootimage=<system>;<host path>`, repeatable; system i386, powerpc, macppc, mac68k or efi (MB:66 cd9660_add_boot_disk). The image is copied to its
  own sectors from the host path, with no directory record of its own and no catalog file: a route to ISO9660-VAL-ELTORITO-020.
- Later options apply to the last image: `no-emul-boot`, `no-boot` (indicator 00), `hard-disk-boot`, `platformid=efi` (MB:194). A size of exactly 1440,
  1200 or 2880 KiB selects floppy emulation, anything else no-emulation (MB:133-146).
- `boot-load-segment` returns failure unless strtoul left ERANGE in errno (MB:219), so the segment would stay 0. `unobserved`.
- Sector count is the whole image rounded up to 2048, in 512-byte units, also for floppy and hard disk (the specification says 1); a 16-bit field, so
  truncated from 32 MiB up (MB:278). System type is the platform code, not the MBR's byte (MB:278).
- Catalog: the validation platform and default entry come from the first image; the others are grouped under one section header per platform, several
  entries each, headers 90 and the last 91 (MB:359 cd9660_setup_boot).

## writers: zisofs (bsdtar)

- `--options zisofs` (needs Rock Ridge, zlib): version 1, `pz`, 32 KiB blocks; a file is kept compressed only if it saves logical blocks; files of one
  block or less and the boot image are left plain (LW:658-676, LW:7483 zisofs_init).
- With the same option an input file that already starts with a zisofs version 1 header (header size 4, block log2 7..30, size 24 or more, plausible
  pointers) is stored as is and gets a ZF with the header's values (LW:7573 zisofs_detect_magic). A possible build route to ZF with log2 16 or 17
  (ISO9660-VAL-ZISOFS-002) and to 14 or 18 (ISO9660-GRD-ZISOFS-012) without a field edit. `unobserved`.

## readers: volume descriptor set (ISO9660-VD-*, ISO9660-INV-VD-*)

- libarchive: scans from sector 16 as far as the read window (at least 8 sectors) and needs a terminator there (LR:497-560): ISO9660-VAL-VD-021 depends on
  the buffer. A type 4..254, a missing CD001, or a descriptor that fails its own check rejects the image (LR:525-550). The first valid PVD wins (LR:865);
  its check requires block size 512, 1024 or 2048, matching both-order halves of volume space size, set size, sequence, block size and path table size,
  version 1, zero reserved bytes (0x20 allowed in the one after the file structure version, as makefs writes) (LR:865-1000). A terminator needs version
  1 and zeros (LR:651). Type 0 version 1 and a type 3 partition are accepted and unused (LR:610-650).
- NetBSD: reads sectors 16..99; any sector without CD001 before the terminator fails the mount, even after a PVD (NV:386-430). First PVD, first type 2;
  no version or reserved checks; other types ignored.
- libisofs: the PVD must be at session start + 16 with version 1 (IF:2673, IF:3095): ISO9660-VAL-VD-013 fails. Later descriptors are read until type 255,
  with no CD001 check on type 2 and no limit; a second PVD and unknown types are ignored with a message (IF:3101-3215).

disagree: a descriptor before the PVD: libarchive and NetBSD read on, libisofs refuses; reserved type: libarchive refuses, the others ignore it

## readers: logical block size 512 and 1024 (ISO9660-VAL-VD-001, ISO9660-VAL-VD-001, ISO9660-GRD-VD-026)

- libarchive: 512, 1024 and 2048 only, else the image is rejected; locations are multiplied by it (LR:675).
- NetBSD: any power of two from DEV_BSIZE to MAXBSIZE (so also above 2048), else EINVAL (NV:310).
- libisofs: the import does not use the field; block numbers are taken as 2048-byte blocks (IF:2697 read_pvm).

disagree: libarchive and NetBSD honour 512 and 1024; by this reading libisofs reads wrong places

## readers: type 2 descriptors and tree choice (ISO9660-TREE-*, ISO9660-JOLIET-*, ISO9660-ENHANCED-*)

- libarchive: Joliet = first type 2 with `%/@`, `%/C` or `%/E`; volume flags not checked (ISO9660-INV-JOLIET-001 accepted) (LR:682). Its block and
  volume size replace the primary's (an unknown invariant). Enhanced and other type 2 descriptors are never read, so an unknown case shows plain
  names. Rock Ridge wins over Joliet, except that a Joliet root at a lower block than the primary root is read first (LR:1155 choose_volume).
- NetBSD: Joliet only when Rock Ridge is absent or `norrip`, `nojoliet` unset, and only if the **first** type 2 descriptor is Joliet with flags bit 0
  clear (NV:406, NV:495-515): a preceding enhanced or unknown type 2 hides it (ISO9660-VAL-VD-003, ISO9660-VAL-VD-005). No enhanced tree.
- libisofs: the last Joliet and the last version-2 descriptor are kept (IF:3135-3200). Rock Ridge first (Joliet with `preferjoliet`), then Joliet,
  enhanced, plain (IF:3228-3260).

disagree: no Rock Ridge, an enhanced tree of its own and no Joliet: libisofs shows it, libarchive and NetBSD the plain names

## readers: path tables (ISO9660-PATHTABLE-*, ISO9660-INV-PATHTABLE-*)

- libarchive only range-checks the L and M locations of a descriptor (LR:865-1000: an L table outside the volume rejects the image). NetBSD's kernel
  reader never uses them (the only mentions are the structure fields, src:sys/fs/cd9660/iso.h:80); no use seen in libisofs fs_image.c. None of them
  settles a path table form.

## readers: multi-section files (ISO9660-VAL-FILE-008 to ISO9660-VAL-FILE-015, ISO9660-GRD-FILE-019, ISO9660-INV-FILE-002, ISO9660-INV-FILE-004)

- libarchive: consecutive records are chained while bit 80 is set and end with the first without it; identifiers are not compared, so
  ISO9660-INV-FILE-002 merges two files; attributes and name come from the first record; a dangling chain is listed as it is (LR:1105-1140).
  Sections are read in stream order: one that lies before the current position warns and ends the data (LR:1737 read_data) (ISO9660-VAL-FILE-010).
- NetBSD: no multi-extent handling: every record is its own entry of the same name, lookup finds the first (src:sys/fs/cd9660/cd9660_lookup.c:248).
- libisofs: chains sections in any block order; a different name after an unfinished chain is an error ("lacks last entry"); Rock Ridge data is taken
  from the final record; a directory of several sections is refused (IF:1593-1690).

disagree: NetBSD lists one name per section; libarchive and libisofs one file (libarchive cannot read backwards)

## readers: shared extents, out-of-order and out-of-range data (ISO9660-VAL-FILE-002 to ISO9660-VAL-FILE-005, ISO9660-GRD-FILE-020, ISO9660-GRD-FILE-021)

- libarchive: without Rock Ridge serial numbers the extent location is the file number, so records that share an extent can come out as hard links
  (ISO9660-VAL-FILE-004); an empty file gets none (LR:1378, LR:1984). A record whose location plus length passes the volume space size is fatal for the
  image (LR:1836 parse_file_info); this also applies to an empty file placed beyond the volume (ISO9660-VAL-FILE-002; location equal to the size
  passes). A directory at a lower position than already read is ignored with a warning (LR:1046) (ISO9660-VAL-FILE-005).
- NetBSD and libisofs seek freely. How they treat an out-of-range extent: `unobserved`.

## readers: interleave and extended attribute records (ISO9660-INTERLEAVE-*, ISO9660-XAR-*)

- libarchive: both ignored (only a debug print, LR:2163-2171): data starts at the extent location, so an XAR is returned as content and interleave
  gaps are included; directories likewise.
- NetBSD: interleave fields ignored. Data starts at extent + XAR length (NV:770); XAR dates, owner and permissions are used only with the `extatt`
  mount option and record version 1 (NN:147 cd9660_defattr).
- libisofs: a nonzero unit size or gap (also ISO9660-VAL-INTERLEAVE-002) is "Unsupported image" and the record fails; XAR length is added to the block,
  per section (IF:1598, IF:1660); XAR content unused.

disagree: XAR: libarchive returns it as data; NetBSD and libisofs skip it. ISO9660-VAL-INTERLEAVE-002: libisofs refuses, the others read it contiguously

## readers: plain and Joliet names (ISO9660-JNAME-*, ISO9660-INV-JNAME-*)

- libarchive Joliet: an odd length drops the last byte; only a trailing `;1` is cut (other versions and a dot before the version stay:
  ISO9660-VAL-JOLIET-002 gives `README.`); `/`, `..`, controls pass through; surrogates go to the UTF-16BE converter; a path above 1024 bytes is fatal
  (LR:1915-1960, LR:1299). Plain names: `;1` and one trailing dot are cut.
- NetBSD: cuts at the first `;` (any version, also a `;` inside a name) and a dot before it (src:sys/fs/cd9660/cd9660_util.c:187 isofntrans);
  lower-cases plain names unless `nocasetrans`; each UTF-16 unit is converted alone, so a surrogate pair gives two sequences
  (src:sys/fs/cd9660/cd9660_util.c:246 wput); a name is cut with `?` at 255 bytes.
- libisofs: cuts `;1` and a dot before it, keeps other versions; converts from UTF-16BE; truncates above 255 (IF:2060-2110).

disagree: `NAME.;1`: libarchive Joliet `NAME.`, NetBSD and libisofs `NAME`; `;2`: only NetBSD cuts it

## readers: sessions (ISO9660-SESSION-*, ISO9660-INV-SESSION-*)

- libarchive: sector 16 of the input only; no session option: ISO9660-VAL-SESSION-001 lists the first session, ISO9660-VAL-SESSION-002 the latest.
- NetBSD: asks the disk for the last session's start (disklabel `p_cdsession` or CDIOREADMSADDR), 0 if neither answers; reads descriptors at
  start + 16, extents absolute (NV:370-390). On an image file without a session source it should behave as libarchive (`unobserved`).
- libisofs: the caller names the start block (read option); the PVD there + 16 fixes the session (IF:3095, IF:2697). No search for later sessions.

agreed: extent locations are absolute in all three

## readers: El Torito (ISO9660-ELTORITO-*, ISO9660-INV-ELTORITO-*)

libarchive and NetBSD have no catalog reader (libarchive only accepts a type 0 version 1 descriptor, any identifier, LR:610; the catalog file is an
ordinary file). libisofs is the only one of the three:

- Boot record: any position after the PVD, needs version 1 and the El Torito identifier, else a message and skipped; the last matching one wins
  (IF:3109-3130) (ISO9660-CHK-VD-029: version other than 1 ignored; ISO9660-VAL-ELTORITO-023: a foreign record does not replace it).
- Validation: header ID 1, 55, AA only: **no checksum**, platform not validated; failure ignores El Torito and the open goes on (IF:2784). A catalog
  block that cannot be read fails the open (ISO9660-GRD-ELTORITO-029).
- Entries: any nonzero indicator is bootable; media byte kept whole; sector count and load segment are kept in signed shorts (ISO9660-VAL-ELTORITO-006).
- Sections: headers 90/91 while the next byte is one of them, the header's count of entries each; 91 ends it; at most 32 images. Extensions (44) are
  not handled: inside a count one is taken as an entry. Only the first 2048 bytes are in the parse buffer and the offset is not bounded
  (ISO9660-VAL-ELTORITO-019). `unobserved`.
- A boot image with no directory record is sized up to the next known block, not from the sector count (IF:3681) (ISO9660-VAL-ELTORITO-001 to ISO9660-VAL-ELTORITO-009, ISO9660-VAL-ELTORITO-020).
- The file at the catalog's block becomes the catalog node; a file at a boot image's block is tied to that entry (IF:3384-3525).

disagree: ISO9660-CHK-ELTORITO-028: libisofs accepts a bad checksum

## readers: zisofs (ISO9660-ZISOFS-*, ISO9660-INV-ZISOFS-*)

- NetBSD: no zisofs support seen (no ZF handler in src:sys/fs/cd9660/cd9660_rrip.c); the stored bytes and length are returned.
- libarchive: `ZF` version 1 with `pz` only; `Z2` and version 2 are skipped (stored bytes) (LR:2332). Block log2 outside 15..17 silently turns zisofs
  off (stored bytes) (LR:2754). Magic, size and block log2 must match the ZF and header size must be 4, else fatal (an unknown case fails)
  (LR:1565-1585). Each block pointer must equal the current position and not decrease (fatal); a zero-length block gives a **whole** block of zeros,
  also when it is the last partial one (LR:1600-1690). Size: little-endian half. ISO9660-VAL-ZISOFS-005: no ZF, plain file.
- libisofs: `ZF` or `Z2`; `pz` needs version 1, `PZ` version 2, else "Invalid ZF entry" and the file stays as stored (IF:1915-1940); version 1 size is
  the little-endian half (libisofs:libisofs/rockridge_read.c:660). Decoding follows the **file header**, not ZF (log2 15..17 for v1, 15..20 for v2,
  a longer header skipped) (Z:881). The first pointer is not compared with the position; a short block that is not the last, or output longer than the
  size, is an error; a zero-length block is zeros, cut to size only if last (Z:946).

disagree: an unknown case (longer header): libarchive fails, libisofs reads; version 2: only libisofs; ISO9660-INV-ZISOFS-002: libarchive refuses,
libisofs follows the header
