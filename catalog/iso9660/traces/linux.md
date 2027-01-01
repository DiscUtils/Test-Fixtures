# Reader trace: linux v7.3 `fs/isofs` (areas `directory`, `rockridge`, `volume`, `file`, `joliet`, `zisofs`, `session`, `tree`, `eltorito`)

Paths are relative to the linux v7.3 tree. "LE half" means only the little-endian half of a both-order field is read (`linux:fs/isofs/isofs.h:104 isonum_733`); the big-endian half is never compared. Outcomes not settled by the code are marked `unobserved`. Build switches: `CONFIG_JOLIET`, `CONFIG_ZISOFS` (both `linux:fs/isofs/Kconfig:19`, `:31`); the build host's values are not known from the sources.

Three facts apply to most Rock Ridge outcomes below:

- **Attribute errors are ignored.** `isofs_read_inode` drops the return value of `parse_rock_ridge_inode` (`linux:fs/isofs/inode.c:1414 isofs_read_inode`). An `-EIO` while parsing attributes leaves the values applied so far, the rest at their ISO defaults, and the access succeeds.
- **Name errors hide the entry.** A negative return of `get_rock_ridge_filename` makes readdir skip the record silently and lookup never match it (`linux:fs/isofs/dir.c:188 do_isofs_readdir`, `linux:fs/isofs/namei.c:106 isofs_find_entry`).
- **A bad entry length drops the name.** `rr->len < 3`, or an entry that runs past the area, goes to `out` with `ret = 0`, so the function returns 0 even after NM bytes were collected: the ISO identifier is shown, and a pending CE is not followed (`linux:fs/isofs/rock.c:234 get_rock_ridge_filename`, `:245`).

## read: open, Rock Ridge and Joliet choice

Cases: ISO9660-VAL-SUSP-001, ISO9660-VAL-SUSP-001, ISO9660-VAL-SUSP-003, ISO9660-VAL-SUSP-004, ISO9660-VAL-SUSP-022, ISO9660-VAL-SUSP-022, ISO9660-GRD-SUSP-023.

- Descriptors are scanned from sector 16 (plus session start) to below 100. The first primary descriptor is kept. A type 2 descriptor with escape `25 2F` ends the scan at once, also under `nojoliet`; level 1/2/3 for third byte 40/43/45 (`linux:fs/isofs/inode.c:626`, `:643`, `:657 isofs_fill_super`).
- The root extent is the descriptor's root record location plus its extended attribute length; the root inode is then read from the first record of that extent, so size, date, flags and attributes of the root come from its `.` record (`linux:fs/isofs/inode.c:770`, `:870 isofs_fill_super`).
- `s_rock` starts at 2 (allowed, not announced) unless `norock` (`linux:fs/isofs/inode.c:840`). Any ER entry whose `len_id` fits inside the entry sets it to 1. The identifier, version, descriptor and source lengths are not checked, ES is not read, and several ERs change nothing (`linux:fs/isofs/rock.c:381 parse_rock_ridge_inode_internal`, `:600` default). So `RRIP_1991A`, `IEEE_1282`, `IEEE_P1282` and an AAIP-only ER behave the same.
- An ER whose `len_id` overruns stops parsing of that record; it is not counted (`linux:fs/isofs/rock.c:383`).
- Rock Ridge announced (`s_rock` 1) wins over Joliet. With `s_rock` 2 and a Joliet descriptor, Rock Ridge is switched off and the Joliet root is used (`linux:fs/isofs/inode.c:908 isofs_fill_super`). So SP and RR entries without ER (ISO9660-VAL-SUSP-022, ISO9660-VAL-SUSP-022) show Joliet names on a Joliet disc.
- Without Joliet, `s_rock` 2 still parses every entry: NM, PX, SL and the others apply without ER (`linux:fs/isofs/rock.c:219`, `:330`).
- `s_rock` 1, Joliet present and a primary root whose first block holds fewer than 3 records: Rock Ridge off, Joliet used (`linux:fs/isofs/inode.c:550 rootdir_empty`, `:892`). An unreadable primary root with a different Joliet root does the same (`:876`).
- A root inode that is not a directory after PX fails the mount (`linux:fs/isofs/inode.c:933`).

## check: SP, skip length and XA

Cases: ISO9660-VAL-SUSP-001, ISO9660-VAL-SUSP-002, ISO9660-VAL-SUSP-002, ISO9660-VAL-SUSP-020, ISO9660-VAL-SUSP-020, ISO9660-VAL-SUSP-021, ISO9660-INV-SUSP-003.

- The system use area starts at 33 + LEN_FI rounded up to even; its length is LEN_DR minus that (`linux:fs/isofs/rock.c:53 setup_rock_ridge`).
- SP with `BE EF` sets the global skip `s_rock_offset`, which every later record's area is advanced by (`linux:fs/isofs/rock.c:43 check_sp`, `:64`). The root `.` record that carries SP is read before the skip is known.
- SP is honoured in **any** record, not only the root's `.`: a different LEN_SKP in another record changes the skip for every record parsed afterwards, so the result depends on access order (`linux:fs/isofs/rock.c:253`, `:373`, `:778`).
- SP with wrong check bytes stops parsing of that record (the name function returns 0 → ISO name); ER behind it is not seen (`linux:fs/isofs/rock.c:254`, `:373`).
- No SP (ISO9660-VAL-SUSP-020, ISO9660-VAL-SUSP-020): entries are parsed from offset 0; nothing requires SP.
- XA retry: if no SP has been seen and `s_rock` is still 2 after parsing a record's attributes, it is parsed again with the first 14 bytes skipped (`linux:fs/isofs/rock.c:703 parse_rock_ridge_inode`). This is how an XA disc's root `.` yields SP (skip 14) and ER. The name and symlink functions have no retry (`linux:fs/isofs/rock.c:224`, `:757`). Without SP and ER, the second pass reads from the middle of the entries; its effect depends on the bytes (`unobserved`).
- XA bytes read as an entry: the third byte is normally 0, so the length check ends that pass (`linux:fs/isofs/rock.c:350`).

## check: SUSP entry walk

Cases: ISO9660-VAL-RRNAME-001, ISO9660-VAL-SUSP-005, ISO9660-SUSP-006, ISO9660-VAL-SUSP-006, ISO9660-VAL-RRNAME-001, ISO9660-GRD-SUSP-026, ISO9660-GRD-SUSP-027, ISO9660-GRD-SUSP-028, ISO9660-CHK-SUSP-029, ISO9660-VAL-DIR-005, ISO9660-VAL-NAME-001.

- The walk runs while more than 2 bytes remain (`linux:fs/isofs/rock.c:227`, `:343`); 1 or 2 trailing bytes are ignored.
- A tail of 3 or more zero bytes reads as an entry of length 0: parsing of the record ends, and in the name function the collected NM is **discarded** (ISO name shown) and a CE is not followed (`linux:fs/isofs/rock.c:234`).
- Unknown signatures (AA, AL, XX), PD, ES, SF, PL and ST are skipped by their length (`linux:fs/isofs/rock.c:297`, `:600`). ST does **not** end the area: bytes after it are parsed as entries, with the outcomes of this section.
- Each entry is checked against the bytes remaining in the area, not against its own length: minimum 4, SP 7, CE 28, ER 8, RR 5, PX 36, PN 20, SL 7, NM 5, CL/PL 12, TF 5, ZF 16. Fewer remaining → `-EIO` (`linux:fs/isofs/rock.c:148 rock_check_overflow`).
- A known entry whose own length is shorter than its type needs, with enough bytes after it, is read into the following bytes; no refusal (ISO9660-GRD-SUSP-028).
- An entry length that runs past the area: the entry is not processed, parsing ends without error, name falls back to the ISO identifier (`linux:fs/isofs/rock.c:245`, `:361`).
- The version byte is never read (ISO9660-CHK-SUSP-029).
- Non-SUSP bytes in the area of a plain disc (XA, private data) are parsed too unless `norock`: usually ended by the length check, but bytes that fail `rock_check_overflow` hide the entry from listing (`linux:fs/isofs/dir.c:188`; which bytes a writer leaves is `unobserved`).

## check: continuation areas (CE)

Cases: ISO9660-VAL-SUSP-007, ISO9660-VAL-SUSP-008, ISO9660-VAL-SUSP-009, ISO9660-VAL-SUSP-010, ISO9660-VAL-SUSP-011, ISO9660-VAL-SUSP-012, a removed invariant (two CE entries in one area) to ISO9660-INV-SUSP-008.

- CE only stores block, offset and length (LE halves); the area is read after the current one is exhausted, so entries after CE are processed first (`linux:fs/isofs/rock.c:257`, `:376`, `:787`). Two CEs in one area: the last wins.
- Refused with `-EIO` if offset > block size − 4, length > block size, or offset + length > block size (logical block size) (`linux:fs/isofs/rock.c:94 rock_continue`); or block ≥ Volume Space Size (`:104`).
- Block 0 means no continuation: silently ignored (`linux:fs/isofs/rock.c:113`). Length 0 with a nonzero block reads an empty area.
- The 32nd continuation area of a record is `-EIO`, so 31 are followed (`linux:fs/isofs/rock.c:79`, `:122`). A loop ends the same way.
- No ordering rule between a continuation area and the directory; several records may use one block at different offsets (`linux:fs/isofs/rock.c:124`).
- Effect of `-EIO`: name → entry hidden; attributes → ignored (partial); symlink → readlink `EIO` (`linux:fs/isofs/rock.c:800`).

## read: NM names

Cases: ISO9660-VAL-RRNAME-001 to ISO9660-VAL-RRNAME-007, ISO9660-VAL-RRNAME-009, ISO9660-INV-RRNAME-002, ISO9660-INV-RRNAME-003, ISO9660-INV-RRNAME-001 to ISO9660-INV-RRNAME-005, ISO9660-INV-RRNAME-006.

- All NM pieces of the record and its continuation areas are concatenated in order. The CONTINUE flag is not used: an NM after a final one is appended, and a last NM with CONTINUE just ends (`linux:fs/isofs/rock.c:262`, `:277`, `:290 get_rock_ridge_filename`).
- CURRENT or PARENT flag (2, 4): that piece is ignored, on any record (`linux:fs/isofs/rock.c:274`). Any flag bit outside 1, 2, 4 (e.g. 0x20 host): kernel message, piece ignored (`:277`).
- No NM, or only empty or ignored pieces: the ISO identifier is used with the plain-tree rules (`linux:fs/isofs/dir.c:190`, `linux:fs/isofs/namei.c:107`). `.` and `..` are recognised by identifier bytes 00 and 01 before any NM (`linux:fs/isofs/dir.c:156`, `:166`).
- A piece is cut at its first NUL; later pieces are still appended (`linux:fs/isofs/rock.c:287`).
- A piece that would take the total past 255 is dropped together with all later ones; the whole pieces that fit are the name (`linux:fs/isofs/rock.c:283`).
- Bytes are passed through unchanged: no charset conversion, no case mapping, `;1` and dots stay (`linux:fs/isofs/rock.c:290`).
- A name with `/`: the readdir name check returns `-EIO` (`linux:fs/readdir.c:155 verify_dirent_name`); the listing result at the syscall is `unobserved`. No path lookup can name it.
- A name equal to `.` or `..` is emitted by readdir as recorded; a path lookup of it never reaches the file system (VFS, `unobserved` here).
- Two records with the same NM name: both listed; lookup returns the first in record order (`linux:fs/isofs/namei.c:66`, `:136`).

## check: RR flags entry

Cases: ISO9660-VAL-RRNAME-008, a removed invariant (an RR flags entry that omits ...).

- Name: an RR entry without the NM bit (8) ends the walk with return 0 → ISO name; later NM and RE are not seen (`linux:fs/isofs/rock.c:249`).
- Attributes, only without `CONFIG_ZISOFS`: RR without any of PX, TF, SL, CL ends the walk; with `CONFIG_ZISOFS` RR is ignored (`linux:fs/isofs/rock.c:365`). The test is "any of", so RR omitting one of them changes nothing while another is set.
- Symlink: RR without the SL bit ends the walk → readlink `EIO` if no SL was read before (`linux:fs/isofs/rock.c:773`, `:813`).

## read: PX attributes

Cases: ISO9660-VAL-RRATTR-001 to ISO9660-VAL-RRATTR-007, a removed invariant (PX uid or gid 0xFFFFFFFF), ISO9660-CHK-RRATTR-022 to ISO9660-INV-RRATTR-005, ISO9660-INV-RRATTR-008.

- Mode (all bits, including type, set-uid, set-gid, sticky), link count, uid and gid are taken from the LE halves; the serial number of a 44-byte PX is never read (`linux:fs/isofs/rock.c:394`).
- uid/gid are 32 bits; `0xFFFFFFFF` is an invalid id, which `stat` shows as the overflow id (65534 by default) (`linux:fs/isofs/rock.c:397`; the mapping is VFS behaviour, `unobserved` here).
- No PX: the ISO defaults stay: directory or regular by the record flag, mode 0555, uid 0, gid 0, 1 link (`linux:fs/isofs/inode.c:1322`, `:1343`, `:1347 isofs_read_inode`).
- A mode that is no known file type: `Invalid file type`, `-EIO`; the name is listed, `stat` fails (`linux:fs/isofs/inode.c:1453`).
- The PX type, not the record flag, picks the operations (`linux:fs/isofs/inode.c:1430`). But a record **flagged** as directory is resolved to the first record of its extent, whose PX is used (`linux:fs/isofs/isofs.h:196 isofs_normalize_block_and_offset`). A regular record with a directory PX mode is read as a directory from its own extent.
- A directory's attributes therefore come from its own `.` record, not from the parent's record (ISO9660-VAL-RRATTR-003) (`linux:fs/isofs/namei.c:137`).
- Two PX (or PN) entries: the last one processed wins (`linux:fs/isofs/rock.c:364`).
- Hard links: each record is its own inode (number from record position), with the PX link count; the shared extent and serial number join nothing (`linux:fs/isofs/inode.c:1315`, `linux:fs/isofs/isofs.h:152 isofs_get_ino`).
- A FIFO or socket PX mode makes that special file (`linux:fs/isofs/inode.c:1449`).

## read: PN device numbers

Cases: ISO9660-VAL-RRATTR-008, ISO9660-VAL-RRATTR-009, ISO9660-VAL-RRATTR-016, ISO9660-VAL-RRATTR-009, ISO9660-INV-RRATTR-001.

- If high = 0 and low > 255: device = (low >> 8, low & 0xFF). Otherwise device = (high, low), low taken whole as the minor (`linux:fs/isofs/rock.c:400`, `:415`).
- So high 0, low > 255 meant as a minor of major 0 is split (ISO9660-VAL-RRATTR-009). The low-packed form cannot carry a minor above 255 beyond what the shift gives.
- A device with no PN has device number 0:0; no refusal (`linux:fs/isofs/inode.c:1452`).

## read: TF times

Cases: ISO9660-VAL-RRATTR-010 to ISO9660-VAL-RRATTR-014, ISO9660-VAL-RRATTR-011, ISO9660-VAL-TIME-002, ISO9660-GRD-RRATTR-023, ISO9660-INV-RRATTR-007.

- Stamps are read in bit order for creation (1), modify (2), access (4), attributes (8); the index counts only stamps actually read. Creation goes to ctime, and attributes then overwrites ctime. Backup, expiration and effective are not read (`linux:fs/isofs/rock.c:424`).
- Creation without attributes: ctime = creation (ISO9660-VAL-RRATTR-011) (`linux:fs/isofs/rock.c:437`).
- Long form (bit 7): 17-byte stamps; hundredths become nanoseconds (`linux:fs/isofs/util.c:24 iso_date`). A year before 1900 gives time 0 (1970-01-01) (`:48`); years after 2155 are converted normally.
- The zone byte is signed, in 15-minute units, applied only within −52..+52; outside it is ignored (`linux:fs/isofs/util.c:54`, `:82`).
- A stamp that does not fit the entry length is skipped, as are those after it; the record date stays (`linux:fs/isofs/rock.c:437`).
- A time absent from TF keeps the directory record's date (`linux:fs/isofs/inode.c:1397`).
- All-zero short stamp: converted as month 0 day 0 of 1900 (about 1899-11-30), not treated as absent (`linux:fs/isofs/util.c:37`, `:51`). All-`0` long stamp: year < 1900 → 0.
- Out-of-range fields are not checked; `mktime64` normalises them arithmetically (exact value `unobserved`) (`linux:fs/isofs/util.c:51`).

## read: directory record date

Cases: ISO9660-VAL-TIME-001 to ISO9660-VAL-TIME-005, ISO9660-INV-TIME-001, ISO9660-INV-TIME-002.

- ctime, atime and mtime are all the 7-byte record time (`linux:fs/isofs/inode.c:1397`). Year = byte + 1900 (0..255, so 1900..2155); zone as above; no field validation (`linux:fs/isofs/util.c:37`, `:82`). −48 and +52 are applied; −53 or +53 ignored.
- All seven bytes zero: about 1899-11-30. The time is stored without clamping (`linux:fs/isofs/inode.c:1398`); what userspace prints is `unobserved`.

## read: SL symbolic links

Cases: ISO9660-VAL-SYMLINK-001 to ISO9660-VAL-SYMLINK-006, a removed case (SL components with the VOLROOT (0x10) ...), a removed invariant (a target longer than 4095 bytes) to ISO9660-VAL-SYMLINK-009.

- Target comes only from SL entries; the record's data length and extent are not used (`linux:fs/isofs/rock.c:715 rock_ridge_symlink_read_folio`, `:617 get_symlink_chunk`).
- Components: flags without bit 0 of 0 = text, 2 = `.`, 4 = `..`, 8 = `/`; `/` is added after a component unless it is root or has component CONTINUE (`linux:fs/isofs/rock.c:635`, `:684`). So an empty text component yields `//` or a trailing `/`, and a root component in the middle yields `a//…`.
- Any other flag (0x10, 0x20, combinations): kernel message, no text, but the separator is still added (`linux:fs/isofs/rock.c:659`).
- Between SL entries `/` is added only if the SL has CONTINUE and its last component is neither continued nor root (`linux:fs/isofs/rock.c:667`). A further SL after one without CONTINUE is appended with no separator (ISO9660-INV-RRLINK-005). CONTINUE on the last SL leaves a trailing `/` (ISO9660-INV-RRLINK-004).
- Component running past the entry: `-EIO` for readlink and attribute parse stops (`linux:fs/isofs/rock.c:470`, `:633`).
- Longer than 4095 bytes: readlink `EIO` (`linux:fs/isofs/rock.c:637`, `:783`).
- NUL in a text component: copied; the returned string ends there (`linux:fs/isofs/rock.c:639`). `/` in text is copied unchanged.
- `st_size` is computed from the components (`linux:fs/isofs/rock.c:466`), and the VFS terminates the target at that size (`linux:fs/namei.c:6502 page_get_link`).
- PX symlink without SL (ISO9660-INV-RRLINK-003): readlink `EIO` (`linux:fs/isofs/rock.c:803`). An SL with no components that is last in its area has fewer than 7 bytes left → overflow `-EIO`: in attribute and name parsing too, so the entry is **hidden** (`linux:fs/isofs/rock.c:148`, `:237`).
- SL on a file or directory (ISO9660-VAL-SYMLINK-009): the type stays, but `i_size` is overwritten with the target length, so the file or directory is cut to that length (`linux:fs/isofs/rock.c:466`).
- A symlink record crossing a logical block end: `EIO` (`linux:fs/isofs/rock.c:749`).

## read: relocation (CL, PL, RE)

Cases: ISO9660-VAL-RELOC-001 to ISO9660-VAL-RELOC-006, ISO9660-VAL-RELOC-001, ISO9660-GRD-RELOC-008 to ISO9660-INV-RRRELOC-005.

- CL: the inode reads the record at offset 0 of the given block (its `.`) and copies mode, links, uid, gid, rdev, size, blocks and times; the contents are read from that block. The placeholder's own PX, size and dates are replaced (`linux:fs/isofs/rock.c:522`). The name is the placeholder's NM or identifier.
- RE: the record is skipped by readdir and lookup, with or without any CL naming it (`linux:fs/isofs/rock.c:294`). The relocation directory is an ordinary directory, whatever its name: with only RE children it lists empty; ordinary files in it are listed (`linux:fs/isofs/dir.c:188`). The cause of relocation (depth or path length) is not looked at; names are those of the CL placeholders, so mangled names under the relocation directory do not show.
- PL is not handled at all; `..` comes from the path walked (the placeholder's parent) (`linux:fs/isofs/dir.c:166`, `linux:fs/isofs/rock.c:600`). A wrong or disagreeing PL changes nothing.
- CL LE half only (ISO9660-INV-RRRELOC-004).
- CL equal to the block of the placeholder's own record when that record is at offset 0: refused, error ignored (`linux:fs/isofs/rock.c:530`); `i_first_extent` is left as the record's.
- A `.` of the target that itself carries CL: "Recursive directory relocation is not supported"; that parse stops, the target inode still loads with what was parsed before (`linux:fs/isofs/rock.c:523`, `linux:fs/isofs/inode.c:1414`).
- CL to an unreadable block: the placeholder stays a non-directory with its extent already redirected to that block (`linux:fs/isofs/rock.c:537`, `:540`). To a readable non-directory block: whatever bytes are at offset 0 are used as a record; under 33 bytes → `-EIO`, same result (`linux:fs/isofs/inode.c:1295`); other contents `unobserved`.
- CL to an ancestor: the placeholder opens as a copy of the ancestor; looking up a subdirectory there that is already an ancestor in the path gives `ELOOP` (`linux:fs/dcache.c:3263 d_splice_alias_ops`); the exact walk result is `unobserved`.

## check: directory record bounds and sector ends

Cases: ISO9660-VAL-DIR-002, ISO9660-VAL-DIR-003, ISO9660-VAL-DIR-004, ISO9660-INV-DIR-006, ISO9660-GRD-DIR-015 to ISO9660-INV-DIR-004, ISO9660-INV-DIR-006, ISO9660-GRD-DIR-018, ISO9660-GRD-DIR-020, ISO9660-INV-DIR-014, ISO9660-DMG-DIR-021.

- Valid record: at least 33 bytes left in the logical block, LEN_DR ≥ 33, LEN_FI ≤ LEN_DR − 33, LEN_DR within the block (`linux:fs/isofs/namei.c:13 isofs_dir_record_valid`). Otherwise readdir returns `EIO` ("Corrupted directory entry") and lookup stops with "not found" (`linux:fs/isofs/dir.c:132`, `linux:fs/isofs/namei.c:96`).
- The block is the **logical** block: on 512 or 1024 byte volumes a record lying across a block boundary inside a sector is refused (ISO9660-VAL-DIR-004) (`linux:fs/isofs/dir.c:89`).
- A zero length byte moves to the next logical block; bytes after it are not read; wholly zero blocks are stepped over (`linux:fs/isofs/dir.c:119`, `linux:fs/isofs/namei.c:82`). A record ending at the block end moves on the same way.
- Records are stepped by exactly LEN_DR; odd values are accepted (`linux:fs/isofs/dir.c:127`).
- The walk stops at the directory's data length: a record starting before it is used even if it ends past it; stale records after it are not listed (`linux:fs/isofs/dir.c:104`). No sector multiple is required.
- Data length 0: empty listing, not even `.` and `..`; lookups fail (`linux:fs/isofs/dir.c:104`, `linux:fs/isofs/namei.c:66`).
- Extent not readable (past the device): listing is empty without error, lookup "not found" (`linux:fs/isofs/dir.c:108`, `linux:fs/isofs/namei.c:73`, `linux:fs/isofs/inode.c:1140 isofs_bread`). Volume Space Size is not checked.
- LEN_FI 0: no entry emitted unless NM supplies a name (`linux:fs/isofs/dir.c:214`).

## read: `.`, `..` and the directory's own record

Cases: ISO9660-VAL-DIR-001, a removed case (a directory's own '.' record states ...), ISO9660-INV-DIR-010, ISO9660-GRD-DIR-019.

- `.` and `..` are identified by LEN_FI 1 with byte 00 or 01, wherever they stand; the VFS supplies their names and targets. A missing one is missing from the listing (`linux:fs/isofs/dir.c:156`, `:166`). Lookup skips names that are one byte 0 or 1 (`linux:fs/isofs/namei.c:133`).
- A directory entered from its parent is loaded from the **first record** of the extent the parent record names (whatever its identifier). Its size, date, flags, mode and the extent actually listed come from that record, not from the parent's record (`linux:fs/isofs/isofs.h:196`, `linux:fs/isofs/inode.c:1355`, `:1402`). So a differing `.` length or date wins (a removed case (a directory's own '.' record states ...)), and a wrong `.` location makes the listing come from the wrong extent (ISO9660-GRD-DIR-019). The `..` location is not used for walking.
- If the first record is not flagged as a directory (and no PX says so), the entry is not a directory (`linux:fs/isofs/inode.c:1322`).
- The root: extent from the volume descriptor, everything else from its first record.

## read: extents, depth, order and loops

Cases: ISO9660-VAL-DIR-006, ISO9660-VAL-DIR-007, ISO9660-VAL-DIR-008, ISO9660-VAL-DIR-009, ISO9660-INV-DIR-005, ISO9660-GRD-DIR-019, ISO9660-INV-DIR-011, ISO9660-INV-DIR-012, ISO9660-INV-DIR-013.

- Extent start = location + extended attribute length; LE halves only (`linux:fs/isofs/inode.c:1402`).
- No depth limit, no path length limit and no parent/child block order; the volume sequence number is never read (`linux:fs/isofs/inode.c:1315` to `:1427`, `linux:fs/isofs/dir.c:85`).
- Order of records is not assumed; lookup is a linear scan and returns the first match, readdir lists all, duplicates included (`linux:fs/isofs/namei.c:66`, `:136`).
- A directory extent not at the first logical block of a sector is read from where it says (`linux:fs/isofs/inode.c:1140`); any device limit is `unobserved`.
- A record pointing at an ancestor or itself: the same directory inode, so the lookup fails with `ELOOP` ("would have caused loop") (`linux:fs/dcache.c:3263`); readdir lists the name.

## check: logical block size at mount

Cases: ISO9660-VAL-DIR-004, ISO9660-INV-DIR-013 (and any 512 or 1024 byte volume).

- Default `block=1024`; the mount block size is at least that and the device's sector size (`linux:fs/isofs/inode.c:1573`, `:612`; `linux:block/bdev.c:249 sb_min_blocksize`). A volume with a logical block size below it is refused ("Logical zone size < hardware blocksize"), so a 512-byte-block volume needs `-o block=512` (`linux:fs/isofs/inode.c:742`). Allowed sizes are 512, 1024, 2048 (`:746`). Then the block size becomes the volume's (`:821`).

## read: plain names

Cases: ISO9660-VAL-NAME-001 to ISO9660-VAL-NAME-013, ISO9660-INV-NAME-001, ISO9660-INV-NAME-001 to ISO9660-VAL-NAME-010.

- Default `map=normal`: A–Z lowered; `.;1` at the end dropped; else `;1` at the end dropped; every other `;` and every `/` becomes `.`; the name ends at the first NUL; all other bytes pass unchanged (`linux:fs/isofs/dir.c:20 isofs_name_translate`).
- Results: `NAME.;1` → `name`; `.EXT;1` → `.ext`; `NAME.EXT;2` → `name.ext.2`; `NAME.` without version keeps the period; a `;` with nothing after → trailing `.`; `;0`, `;32768`, non-digits are not dropped.
- `.;1` and `;1` give an empty name: not listed (`linux:fs/isofs/dir.c:214`). `..;1` gives `.`, which readdir emits as a name (`linux:fs/isofs/dir.c:35`).
- Directory identifiers go through the same translation (dots and version suffixes included).
- No length, level or character-set limit beyond the record size.
- Two identifiers that map to one name (versions never do, case can): both listed, lookup returns the first (`linux:fs/isofs/namei.c:136`).
- Default matching for plain and Rock Ridge trees is exact (`check=strict`) (`linux:fs/isofs/inode.c:923`).

## read: file flags

Cases: ISO9660-VAL-DIR-012 to ISO9660-INV-FLAGS-001, ISO9660-INV-FLAGS-001, ISO9660-INV-FLAGS-002.

- Hidden (bit 0): shown and openable by default; with `hide` neither listed nor found (`linux:fs/isofs/dir.c:180`, `linux:fs/isofs/namei.c:129`).
- Associated (bit 2): neither listed nor found unless `showassoc` (same lines), also when no ordinary file of that name exists.
- Record (bit 3), Protection (bit 4) and reserved bits 5–6 are not read; the extended attribute record is only skipped over, never parsed (`linux:fs/isofs/inode.c:1402`).
- Only bit 1 picks directory or file: `.../S_IFDIR` mode 0555 or `S_IFREG` 0555, uid 0, gid 0 (`linux:fs/isofs/inode.c:1322`, `:1343`).
- A directory record with Associated is hidden like a file. With Record it behaves normally. With Multi-extent (0x80): readdir treats it as a section (not emitted; the next record is emitted with its inode number), while lookup still matches it (`linux:fs/isofs/dir.c:148`, `linux:fs/isofs/namei.c:66`); reading such a directory also collects following sections (`linux:fs/isofs/inode.c:1356`).
- These flag tests use the record in the parent; they apply in Rock Ridge and Joliet trees too.

## mount:hide

`hide` drops records with bit 0 from listing and lookup (`linux:fs/isofs/inode.c:364`, `linux:fs/isofs/dir.c:180`).

## mount:showassoc

`showassoc` (and its alias `unhide`) shows associated files (`linux:fs/isofs/inode.c:367`). The associated file and its namesake are then both listed; lookup returns the one recorded first (`linux:fs/isofs/namei.c:136`).

## mount:map

`map=off` shows the identifier bytes as recorded (with `;1`, `/`, NULs; length LEN_FI) (`linux:fs/isofs/dir.c:209`, `linux:fs/isofs/namei.c:103`). `map=acorn` adds the `ARCHIMEDES` suffix handling (`linux:fs/isofs/dir.c:53 get_acorn_filename`). `map=normal` is the default (`linux:fs/isofs/inode.c:1565`). No effect on NM or Joliet names (`linux:fs/isofs/dir.c:195`).

## mount:check

`check=relaxed` compares case-insensitively; default is strict, except on a Joliet tree (relaxed). On Joliet, trailing dots are also ignored (`linux:fs/isofs/inode.c:202 isofs_dentry_cmp_common`, `:923`, `:940`).

## mount:norock

`norock` turns off all SUSP parsing: ISO names and defaults, no symlinks or devices, CL placeholders are plain files, RE directories are listed (`linux:fs/isofs/inode.c:358`, `linux:fs/isofs/rock.c:219`, `:330`). With Joliet present the Joliet descriptor is used (`linux:fs/isofs/inode.c:711`).

## mount:nojoliet

The Joliet tree is not used (level stays 0) (`linux:fs/isofs/inode.c:361`, `:658`). The type 2 descriptor still ends the descriptor scan (`:670`).

## mount:block

`block=512|1024|2048`; other values refused (`linux:fs/isofs/inode.c:426`). See "logical block size at mount".

## mount:cruft

`cruft` masks each file or directory size to 24 bits (`linux:fs/isofs/inode.c:1373`).

## mount:uid-gid-mode

`uid=`, `gid=` override the defaults and PX (`linux:fs/isofs/inode.c:1416`). `mode=`, `dmode=` set the default for records without PX; they override PX only with `overriderockperm` (`linux:fs/isofs/inode.c:1323`, `:1335`, `:1422`).

## read: volume descriptor walk and choice

Cases: ISO9660-VAL-VD-011 to ISO9660-CHK-VD-029, ISO9660-VAL-VD-020, ISO9660-VAL-VD-021, ISO9660-DMG-VD-027 to ISO9660-CHK-VD-029, ISO9660-CHK-VD-029, ISO9660-DMG-VD-031, (a dropped record) to ISO9660-VAL-VD-005, ISO9660-INV-ENHANCED-001, ISO9660-INV-ENHANCED-003.

- Descriptor sectors are 2048-byte numbers from session start + 16 up to, not including, start + 100 (`linux:fs/isofs/inode.c:626 isofs_fill_super`). A terminator past logical sector 23 is found; one is not required.
- Only a `CD001` sector with type 255 ends the loop (`linux:fs/isofs/inode.c:643`). A sector with another identifier is stepped over, not taken as the end (`:677`, `:691`), so a missing terminator means the scan runs on to start + 99 and then uses the primary found (ISO9660-DMG-VD-027). An unreadable sector before the end fails the mount (`:632`).
- A primary with a wrong identifier is not seen (ISO9660-CHK-VD-028). The exception is High Sierra: `CDROM` at its offset with type 1 is taken as that format, with another type the mount fails (`:678`).
- The first type 1 descriptor wins; later, differing ones are ignored (ISO9660-VAL-VD-015, ISO9660-DMG-VD-031) (`:646`). Types 0, 3 and 4 to 254 are skipped (ISO9660-VAL-VD-013, ISO9660-VAL-VD-014, ISO9660-CHK-VD-029) (`:689`). Descriptor version and file structure version are never read, for any type (ISO9660-CHK-VD-029, ISO9660-INV-ENHANCED-003).
- A type 2 descriptor counts only by bytes 0 and 1 of the escape field at offset 88 being `25 2F` (`:657`). Anything else, including an enhanced descriptor (all zero) and an unknown set, is skipped and the scan goes on (`:673`); its tree is never used ((a dropped record), ISO9660-VAL-VD-003, (a dropped record) to ISO9660-VAL-VD-005). Its version is not read, so version 2 with a Joliet escape is taken as Joliet. A third byte other than 40, 43, 45 ends the scan with level 0.
- The Joliet descriptor **ends the scan** (`:670`). If it stands before the primary, `pri` is still unset: the Joliet descriptor serves as the only one (`:711`), so Rock Ridge in the primary tree is never seen.
- No primary at all: a Joliet descriptor alone mounts by the same path (ISO9660-INV-VD-002); with `nojoliet` that mount, and any set with neither, fails ("Unable to identify CD-ROM format" or `-EINVAL`) (`:698`, `:724`).
- Fields taken: root record location and extended attribute length, volume space size, logical block size; LE halves only (`linux:fs/isofs/isofs.h:91 isonum_723`, `:104 isonum_733`). The root record's length, flags and identifier in the descriptor are not checked (ISO9660-GRD-VD-030); the root's type comes from the first record of its extent (`linux:fs/isofs/inode.c:933`). Identifiers, dates, set size, sequence number, reserved bytes (ISO9660-VAL-VD-016 to ISO9660-VAL-VD-023, ISO9660-VD-011, ISO9660-VAL-VD-022, (a dropped record), ISO9660-CHK-VD-029) and the system area (ISO9660-VAL-VD-012) are not read.
- Block size and volume space size come from the primary even when the Joliet tree is used (`:724` to `:730` run before `:790`), so a differing supplementary value changes nothing ((a dropped record), ISO9660-INV-ENHANCED-001, ISO9660-INV-JOLIET-002 for these fields). The Joliet root comes from the supplementary (`:789`).
- Volume space size is used for `statfs` and to bound CE blocks only (`linux:fs/isofs/inode.c:1006`, `linux:fs/isofs/rock.c:104`). Extents past it are read (ISO9660-VAL-VD-018, ISO9660-INV-VD-008); extents past the device end fail at the read. Image bytes after the volume are never looked at.

## read: logical blocks of 512 and 1024 bytes, offsets above 4 GiB

Cases: ISO9660-VAL-VD-001, ISO9660-VAL-VD-001, ISO9660-GRD-VD-026, ISO9660-VAL-VD-019, (a dropped record), ISO9660-VAL-VD-001. See also "check: logical block size at mount".

- After the descriptor is chosen the superblock block size is set to the logical block size (`linux:fs/isofs/inode.c:821`), and every location, extent and CE block counts in it. Descriptors stay at 2048-byte sector numbers (`:631`).
- Values 0 and 256 are refused as below the mount block size (`:742`); 1536 and 4096 as "Bad logical zone size" (`:746`).
- On a device with 2048-byte sectors (a CD drive) the minimum block size is 2048, so 512 and 1024 volumes are refused there but mount from an image on a 512-byte loop device (`linux:block/bdev.c:249 sb_min_blocksize`, `linux:fs/isofs/inode.c:612`).
- Extents need no sector alignment (`linux:fs/isofs/inode.c:1402`). Locations and sizes are unsigned 32-bit (`linux:fs/isofs/isofs.h:104`); the first extent is held in an `unsigned int` of blocks, so byte offsets above 4 GiB work.

## check: path tables

Cases: ISO9660-VAL-PATHTABLE-001 to ISO9660-VAL-PATHTABLE-005, ISO9660-INV-PATHTABLE-001 to ISO9660-INV-PATHTABLE-006.

- No path table is ever read: the fields are only declared (`linux:include/uapi/linux/iso_fs.h:42`); `fs/isofs` has no use of them. Every path table form and break gives the same listing as a correct image; directories are reached through records only.

## read: data length, extended attribute record, empty and shared extents

Cases: ISO9660-VAL-FILE-001 to ISO9660-VAL-FILE-007, (a dropped record), ISO9660-VAL-FILE-017 to ISO9660-VAL-FILE-018, ISO9660-VAL-FILE-017, ISO9660-GRD-FILE-020, ISO9660-GRD-FILE-021.

- Size is the record's data length, unsigned 32-bit, so 2 GiB to FFFFFFFF are correct sizes (`linux:fs/isofs/inode.c:1355`, `:1364 isofs_read_inode`). `cruft` masks it to 24 bits (`:1373`).
- Data starts at location + extended attribute record length (one byte, in blocks) (`:1402`). The record's contents are never read: its dates, permissions and record format change nothing (ISO9660-VAL-FILE-017).
- The location of an empty file is never used; shared, out-of-order and overlapping extents are not checked. Each record is its own inode (`:1315`).
- Bytes of the last block past the size are not returned (page cache). An extent past the device end: the read fails (`unobserved` whether `EIO` or zeros); volume space size is not checked (ISO9660-GRD-FILE-020, ISO9660-GRD-FILE-021).

## read: files of several sections

Cases: ISO9660-VAL-FILE-008 to ISO9660-VAL-FILE-015, ISO9660-VAL-FILE-018, ISO9660-GRD-FILE-019, ISO9660-INV-FILE-002, ISO9660-INV-FILE-004.

- At inode load, a record with bit 7 set (0x80) starts a walk over the **following records** until one without it; sizes are added. Names, flags and identifiers of those records are not compared, and the walk is not bounded by the directory's data length (`linux:fs/isofs/inode.c:1169 isofs_read_level3_size`).
- The walk steps over a zero length byte to the next block, and joins a record lying across a block end (`:1203`, `:1216`), so ISO9660-VAL-FILE-013 works.
- ISO9660-INV-FILE-002: the next file's record is added as the last section. ISO9660-GRD-FILE-019 (last record of the directory has bit 7): the walk goes on into the blocks after the directory, taking whatever non-zero bytes it finds as records, or ends in `-EIO` at an unreadable block; the sum is data dependent. readdir never emits a name for such a last record (`linux:fs/isofs/dir.c:148`).
- More than 100 records: the walk stops after the 101st with a message and **no error**, so the size is the sum of the first 101 (`linux:fs/isofs/inode.c:1246`, `:1263`). Reading allows 100 section hops (`:1081`), so up to 101 sections read in full.
- Reading: each section's own start (location + its attribute length) and size in **whole blocks** `size >> blockbits` (`linux:fs/isofs/inode.c:1022 isofs_get_blocks`, `:1042`, `:1076`). Section order and contiguity are free (ISO9660-VAL-FILE-010, ISO9660-VAL-FILE-011).
- ISO9660-VAL-FILE-009: the partial last block of a non-final section is skipped by the block count, so from that point the next section's bytes appear at the block boundary below, the content is shifted, and the tail reads past the last section. A section shorter than one block is skipped entirely. A length of 0 is stepped over (ISO9660-VAL-FILE-012).
- readdir emits one entry, from the **final** record's name and flags; `d_ino` is the first record's, unless the listing call resumed inside the group (`linux:fs/isofs/dir.c:140`, `:148`, `:180`). Lookup tests every record and takes the first match (`linux:fs/isofs/namei.c:128`): the first section normally. With differing hidden or associated bits (ISO9660-INV-FILE-004) the listing follows the last record, and lookup can skip the first and open a later section, giving only the size from there on. The record bit is not read.

## read: interleaved files

Cases: ISO9660-VAL-INTERLEAVE-001 to ISO9660-VAL-INTERLEAVE-003, ISO9660-GRD-INTERLEAVE-005, ISO9660-INV-XAR-001.

- A non-zero Interleave Gap Size sets the file size to 0 with a debug message: listed, reads empty, no error (`linux:fs/isofs/inode.c:1376`). Only the inode's own (first) record is tested.
- A non-zero File Unit Size alone only logs; the data is read contiguously (ISO9660-VAL-INTERLEAVE-002, ISO9660-GRD-INTERLEAVE-005) (`:1383`). Neither field is used to locate data.

## read: Joliet names

Cases: ISO9660-VAL-JOLIET-012 to ISO9660-VAL-NAME-004, ISO9660-VAL-JOLIET-012 to ISO9660-VAL-JOLIET-015, ISO9660-INV-JNAME-001 to ISO9660-VAL-JOLIET-011, ISO9660-INV-JNAME-006, ISO9660-INV-TREE-001.

- Used when the Joliet tree was chosen (see "open, Rock Ridge and Joliet choice"). `.` and `..` are taken from the bytes 00 and 01 before decoding (`linux:fs/isofs/dir.c:156`, `:166`).
- Units are UCS-2/UTF-16 big-endian; an odd last byte is dropped (`name_len >> 1`); U+0000 ends the name (`linux:fs/isofs/joliet.c:49`, `:51 get_joliet_filename`; `linux:fs/nls/nls_base.c:189 utf16s_to_utf8s`).
- UTF-8 (the `utf8`/`iocharset=utf8` case, or `CONFIG_NLS_DEFAULT` utf8): surrogate pairs become one 4-byte character; a lone or reversed surrogate is dropped silently (`linux:fs/nls/nls_base.c:204` to `:221`). With a byte charset each unit goes through `uni2char`, `?` where it has none (so two `?` for a pair) (`linux:fs/isofs/joliet.c:28`). The build host's default charset is `unobserved`.
- The converted length is stored in an **unsigned char** (`linux:fs/isofs/joliet.c:45`): a result over 255 bytes is cut to length mod 256, without error, and the suffix rules below then apply to that cut string (ISO9660-VAL-JOLIET-008: 103 three-byte characters plus `;1` give 311, shown as 55 bytes).
- A final `;1` is removed (only if the name is longer than 2); other versions and `;` stay (ISO9660-VAL-NAME-004) (`:57`). Then all trailing periods are removed down to length 1 (`:64`): `dir.` shows `dir`, `name.` `name`; a UCS-2 `..` becomes `.`. A bare `;1` stays `;1` (ISO9660-INV-JNAME-006).
- No other check: controls, `* : ? \ ;` pass (ISO9660-INV-JNAME-004); `/` passes into the name and readdir fails on it as for NM names (`linux:fs/readdir.c:155`) (ISO9660-INV-JNAME-002). Length limits of Annex C are not enforced (ISO9660-VAL-JOLIET-006, ISO9660-VAL-JOLIET-007, ISO9660-VAL-JOLIET-009, ISO9660-VAL-JOLIET-011).
- Lookup converts each record the same way and compares case-insensitively with trailing periods ignored (`linux:fs/isofs/namei.c:112`; see "mount:check"). Volume Flags and the descriptor's identifier strings are never read (ISO9660-INV-JOLIET-001, ISO9660-VAL-JOLIET-015). Version-less identifiers and names without extension need nothing special.
- ISO9660-INV-TREE-001 (Joliet root = primary root): the d-character identifier bytes are decoded in pairs as UCS-2.

## read: tree chosen when trees differ

Cases: ISO9660-VAL-VD-002, (a dropped record), ISO9660-VAL-VD-007, ISO9660-VAL-VD-008, ISO9660-VAL-VD-009, ISO9660-VAL-SESSION-005.

- Exactly one tree is used per mount; nothing is merged, so an object absent from the chosen tree does not exist (ISO9660-VAL-VD-007). Order: Rock Ridge (ER in the primary root), else Joliet, else primary (with SUSP entries still parsed); enhanced never (`linux:fs/isofs/inode.c:908`).
- ISO9660-VAL-VD-008: only with `s_rock` 1 is the primary root tested; its first block holding fewer than 3 records switches to Joliet (`:550`, `:892`). Without ER, Joliet is chosen anyway.
- The Joliet root may lie anywhere, before or after the primary root (ISO9660-VAL-VD-009) (`:912`).
- A later session's tree is judged on its own descriptors and root only: without Rock Ridge or Joliet there, an earlier session's extensions are not consulted (ISO9660-VAL-SESSION-005).

## read: sessions

Cases: ISO9660-VAL-SESSION-001 to ISO9660-VAL-SESSION-006, ISO9660-DMG-SESSION-008, ISO9660-GRD-SESSION-009.

- Session start = `sbsector=`, else the answer of `isofs_get_last_session` (`linux:fs/isofs/inode.c:623`). On an image file or loop device there is no CD-ROM device, so it is 0: the descriptors at sector 16 are used and `session=` is ignored (`:505` to `:540 isofs_get_last_session`). So ISO9660-VAL-SESSION-001, ISO9660-VAL-SESSION-001, ISO9660-VAL-SESSION-003 and ISO9660-VAL-SESSION-006 show the first session on an image unless `sbsector=` is given; ISO9660-VAL-SESSION-002 (rewritten head) shows the last.
- On a drive: `session=N` reads the table of contents entry of track N+1 and uses it if it is a data track; else, and by default, the multisession address, only when `xa_flag` is set (`:508`, `:531`).
- From the start, the scan of "volume descriptor walk" applies. No fallback to sector 16 or an earlier session: nothing found within start + 16 to start + 99 fails the mount (ISO9660-DMG-SESSION-008). The kernel never steps from session to session by Volume Space Size (ISO9660-GRD-SESSION-009: no effect).
- Extent locations are absolute block numbers; the session start is not added (ISO9660-VAL-SESSION-001). A session-only Volume Space Size (ISO9660-VAL-SESSION-001) does not stop extents beyond it, but a Rock Ridge CE block at or past it is `-EIO` (`linux:fs/isofs/rock.c:104`).
- Gaps between sessions are not looked at (ISO9660-VAL-SESSION-004).

## read: El Torito boot record and catalog

Cases: ISO9660-VAL-ELTORITO-001 to ISO9660-VAL-ELTORITO-024, ISO9660-CHK-ELTORITO-028 to ISO9660-VAL-ELTORITO-011, ISO9660-CHK-VD-029.

- The boot record (type 0) is one of the skipped descriptors (`linux:fs/isofs/inode.c:689`), wherever it stands before the Joliet descriptor; its identifier, version and catalog pointer are not read. `fs/isofs` has no boot catalog code: no entry, checksum, media type or image size changes any outcome.
- The catalog and boot images appear only as far as the tree records them (ISO9660-VAL-ELTORITO-001); a hidden image (ISO9660-VAL-ELTORITO-020) or one past the volume (ISO9660-VAL-ELTORITO-024) is not reachable through the file system.

## check: zisofs ZF entry

Cases: ISO9660-VAL-ZISOFS-001 to ISO9660-VAL-ZISOFS-007, ISO9660-GRD-ZISOFS-012 to ISO9660-INV-ZISOFS-002.

- Handled only with `CONFIG_ZISOFS` and without `nocompress`; otherwise the stored bytes and size show (`linux:fs/isofs/rock.c:555`, `:559 parse_rock_ridge_inode_internal`). Also not under `norock` or on a Joliet tree, where no SUSP entry is parsed.
- Needs 16 bytes left in the area (`linux:fs/isofs/rock.c:186`). The version byte is not read; only algorithm `pz` is accepted. Version 2 `PZ` logs "Unknown ZF compression algorithm" and the file shows as stored; `Z2` is an unknown signature, skipped (ISO9660-VAL-ZISOFS-006 to ISO9660-VAL-ZISOFS-007).
- Block size log2 above 17 is refused with a warning (file as stored); anything up to 17 is accepted, so 14 is used as given (ISO9660-GRD-ZISOFS-012) (`:565`). Below the page shift the outcome is `unobserved`.
- Header size and block shift come from ZF, size from the LE half of `real_size` (`:575` to `:588`); the BE half is not compared ((a dropped record)). The file's own header and magic are **never read** (ISO9660-INV-ZISOFS-002): a wrong size is shown as the size, and a wrong header size or block shift misreads the pointers.
- A file with the magic but no ZF entry is ordinary (ISO9660-VAL-ZISOFS-005). `st_blocks` stays that of the stored data.

## read: zisofs data

Cases: ISO9660-VAL-ZISOFS-001 to (a dropped record), (a dropped record), ISO9660-VAL-ZISOFS-008, ISO9660-GRD-ZISOFS-013, ISO9660-GRD-ZISOFS-014, ISO9660-GRD-ZISOFS-015, ISO9660-CHK-ZISOFS-016, (a dropped record), (a dropped record).

- Block pointers are 32-bit LE at byte `4 * (header_size + block)` of the stored file, read through the section map (`linux:fs/isofs/compress.c:244 zisofs_fill_pages`), so a longer header ((a dropped record)) works.
- End below start: `-EIO` (`:264`). Stored block longer than `deflateBound(block size)`: `EIO` (`:61 zisofs_uncompress_block`, `linux:include/linux/zlib.h:514`); ordinary incompressible blocks are within it (ISO9660-VAL-ZISOFS-008). Equal pointers: a block of zeros (`:66`). Size 0: nothing is read.
- No pointer is checked against the stored length or against the header/pointer area (ISO9660-GRD-ZISOFS-015, ISO9660-CHK-ZISOFS-016, (a dropped record)): the bytes there are inflated; a zlib error is `EIO` (`:154`). Whether a pointer past the file hits the end-of-file abort of `linux:fs/isofs/inode.c:1055` (tested against the uncompressed size) or reads following disc blocks depends on the numbers (`unobserved`).
- A stream that ends or runs out early ((a dropped record)) sets no error: the unfilled page is not marked up to date and the read fails with `EIO` (`linux:mm/filemap.c:2533`); data after the short block in the same call may land at shifted positions (`unobserved`). A stream that yields more than a block is not checked.
- An error on a page other than the one asked for is swallowed (`linux:fs/isofs/compress.c:283`). The last partial block is zero-padded past the size (`:292`). No `bmap` for these files (`:369`).

## mount:sbsector

`sbsector=N`: the session starts at 2048-byte sector N (descriptors from N + 16); it takes precedence over `session=` and is not checked (`linux:fs/isofs/inode.c:401`, `:623`).

## mount:session

`session=N` (0 to 98, else refused) means track N + 1; it has no effect without a CD-ROM device; an invalid or non-data track logs an error and falls back to the last session (`linux:fs/isofs/inode.c:391`, `:508`).

## mount:iocharset

`iocharset=` / `utf8` choose the Joliet name conversion; only with `CONFIG_JOLIET`; an unknown charset fails a Joliet mount. No effect on other trees (`linux:fs/isofs/inode.c:375`, `:826`).

## mount:nocompress

`nocompress` ignores ZF: stored bytes and stored size (`linux:fs/isofs/inode.c:432`, `linux:fs/isofs/rock.c:559`).
