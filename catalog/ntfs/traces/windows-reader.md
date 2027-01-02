# Reader trace: windows-reader and chkdsk, areas data and record (NTFS)

Readers: `windows-reader` and `chkdsk` (rules.md section 3), closed. Only Microsoft documents give an outcome for them.

- `documented`: a Microsoft document says it. `unobserved`: no document among the sources says it; Phase 2 observes it.
- `witness` (code): what linux v7.3 `fs/ntfs3` or ntfs-3g 2026.12.17 does. It names what a plausible reader does and is never the expected answer.
- MS-FSA says nothing about damaged on-disk structures (no `STATUS_FILE_CORRUPT`-type outcome for them was found in `ms-fsa:ms-fsa.txt`). So **every damaged case (all `NTFS-INV-*` stubs) is `unobserved` for windows-reader and for chkdsk** unless a line below says otherwise.
- MS-FSA is an abstract object model: it states behaviour on stream properties, not on attribute records or runs.
- DevNotes pages are stated valid for NTFS 3.0 and 3.1 only (`win32:desktop-src/DevNotes/attribute-record-header.md:244`). Nothing here is documented for 1.2.
- Pointer prefixes: `web:` = `.corpus-work/ntfs/web/`; `ntfs3:` = `linux:fs/ntfs3/`; `ntfs-3g:` = `ntfs-3g:libntfs-3g/`.

## check: chkdsk verdict [all NTFS-INV-DATA, NTFS-INV-LZNT, NTFS-INV-WOF, NTFS-INV-ATTR, NTFS-INV-LIST, NTFS-INV-MFT, NTFS-INV-REC stubs]

- Exit codes: `unobserved` as a document claim. The chkdsk command page is not in the fetched `windowsserverdocs` tree, and no saved web page lists the codes. The mapping in `catalog/ntfs/rules.md` section 3 is marked (test) and is not a source.
- What chkdsk reports for any form or damage here: `unobserved`.
- documented, general only: chkdsk scans and repairs NTFS volumes, also online (`windowsserverdocs:WindowsServerDocs/storage/file-server/ntfs-overview.md:20`); self-healing repairs minor corruption in the background (`:18`); a volume with detected corruption can be flagged as needing chkdsk (`windows-driver-docs-ddi:wdk-ddi-src/content/ntifs/nf-ntifs-_fsrtl_advanced_fcb_header-fsrtlnotifyvolumeevent.md:207`).
- documented: NT 4.0's Chkdsk does not work on volumes formatted or upgraded by Windows 2000; the tools check the version (`web:w2k-filesystems.txt:39`).

## check: resident and non-resident stream read [NTFS-VAL-DATA-001, NTFS-VAL-ATTR-001, NTFS-VAL-COMPRESS-007, an unknown case]

- documented: a resident value is in the file record, a non-resident value is in clusters named by the mapping pairs (`win32:desktop-src/DevNotes/attribute-record-header.md:102-105,248`). Names are up to 255 characters at `NameOffset`, undefined when `NameLength` is 0 (`:116,123`).
- documented: a read at or past the stream size fails `STATUS_END_OF_FILE`; a read crossing it is cut to the size (`ms-fsa:ms-fsa.txt:2016-2017` 2.1.5.3).
- documented: asking retrieval pointers of a resident stream returns `STATUS_END_OF_FILE` (`ms-fscc:ms-fscc.txt` FSCTL_GET_RETRIEVAL_POINTERS reply, error table, line 1555).
- NTFS-VAL-COMPRESS-007 (compression flag on a resident `$DATA`, stored plain) and an unknown case (resident `:WofCompressedData`): `unobserved`. Witness: ntfs-3g clears the compression flag bits it finds on an empty value (`ntfs-3g:attrib.c:492-504`).

## check: mapping pairs decoding [NTFS-VAL-DATA-002, an unknown case, NTFS-VAL-DATA-003, an unknown case, an unknown case, NTFS-VAL-DATA-006, NTFS-DATA-010]

- documented: a zero-terminated stream; count byte = v + l*16; v bytes and l bytes are signed, sign-extended to 64 bits and added to the running VCN and LCN (`win32:desktop-src/DevNotes/attribute-record-header.md:250-265`). Covers NTFS-VAL-DATA-002 (any width) and an unknown case (negative delta).
- documented: "If this produces a CurrentLcn of 0, then the VCNs ... are unallocated" (`:263`).
  - an unknown case (delta 0 giving LCN 0, as `$Boot`): read literally, the document calls it unallocated, while the stub says it is allocated at cluster 0. What Windows does is `unobserved`; raise this with the stub.
  - NTFS-VAL-DATA-003 (hole as offset width 0): the document does not say what an l of 0 means apart from that sentence: `unobserved`. Witness: ntfs3 and ntfs-3g treat an omitted offset as sparse (`ntfs3:run.c:1026 run_unpack`, `ntfs-3g:runlist.c:784 ntfs_mapping_pairs_decompress_i`).
  - NTFS-DATA-010 (1.2, LCN -1): `unobserved`. Witness: ntfs-3g recognises a delta or LCN of -1 (`ntfs-3g:runlist.c:911-913`).
- an unknown case (`TotalAllocated` present): the field is documented (`attribute-record-header.md:233-236`), its presence condition is not. Witness: ntfs3 requires the longer header for a first extent of a sparse or compressed attribute (`ntfs3:record.c`, after line 346).
- NTFS-VAL-DATA-006 (non-resident, no runs, HighestVcn -1): `unobserved`. A read returns end of file by the size rule above (documented).

## check: read past valid data length and allocation slack [NTFS-VAL-DATA-004, an unknown case]

- documented: unbuffered read with offset at or past ValidDataLength returns zeros; one crossing it reads up to it and zeroes the rest (`ms-fsa:ms-fsa.txt:2021-2040` 2.1.5.3). The buffered path reads the cache (same section); it gives no separate zero rule there.
- documented: `ValidDataLength` is the highest initialised byte plus 1, "rounded to the nearest cluster boundary" on disk (`attribute-record-header.md:229`). Whether Windows stores it unrounded is `unobserved`.
- documented: `SetFileValidData` moves it without writing, so a read can then return old cluster content (`sdk-api:sdk-api-src/content/fileapi/nf-fileapi-setfilevaliddata.md:104-108`).
- documented: reads are bounded by the size, not the allocation (`ms-fsa:ms-fsa.txt:2016-2017`), so slack in an unknown case is never returned.
- Witness: ntfs3 zero-fills past its valid size (`ntfs3:frecord.c:2325 ni_read_frame`).

## check: large files [NTFS-VAL-DATA-005]

- documented: sizes and VCNs are 64-bit (`attribute-record-header.md:184-229`); a read past 0x7fffffffffffffff fails `STATUS_INVALID_PARAMETER` (`ms-fsa:ms-fsa.txt` 2.1.5.3, before line 2016). Nothing else is special for files over 4 GiB.

## check: sizes held in the folder index [NTFS-VAL-INFO-004]

- What Windows lists versus what it reports from an open handle when the index copy is stale: `unobserved`. MS-FSA only says the duplicated information is updated on certain operations (`ms-fsa:ms-fsa.txt` 2.1.4.19, referred to at line 1650).

## check: named streams and stream names [NTFS-VAL-DATA-007, NTFS-VAL-RECORD-008, an unknown case, NTFS-VAL-RECORD-008, NTFS-VAL-DATA-009]

- documented: every file has a default unnamed stream; a folder has no default data stream but can have named ones (`ms-fscc:ms-fscc.txt:708-710` 2.1.4). Covers NTFS-VAL-RECORD-008 and NTFS-VAL-RECORD-008.
- documented: all Unicode characters are legal in a stream name except `\ / :` and 0x00; at most 255 characters (`ms-fscc:ms-fscc.txt:744-749` 2.1.5.3). So `* ? < > |` and U+0005 are legal (an unknown case). Non-BMP and unpaired surrogates: no special rule.
- documented: `FileStreamInformation` returns each stream as `:<name>:$DATA` with its size and allocation size (`ms-fsa:ms-fsa.txt:4876` 2.1.5.12.29). Named streams are implemented by NTFS and UDFS only (footnote <53>).
- NTFS-VAL-DATA-009 (`$BadClus:$Bad`): whether Windows lets user code open it or lists it: `unobserved`. Witness: ntfs3 loads `$BadClus` at mount (`ntfs3:super.c:1560`).

## check: sparse attribute [NTFS-VAL-DATA-008, NTFS-VAL-DATA-003]

- documented: an application reading a sparse file sees it transparently; zeroed portions come back as zeros (`win32:desktop-src/FileIO/sparse-file-operations.md:21`).
- documented: the sparse attribute is set per stream (`ms-fsa:ms-fsa.txt:4312-4326` 2.1.5.10.38); `FSCTL_QUERY_ALLOCATED_RANGES` returns the whole requested range for a non-sparse stream and skips holes (LCN -1) for a sparse one (`ms-fsa:ms-fsa.txt:3601-3613`); retrieval pointers give LCN -1 for a hole (`ms-fscc:ms-fscc.txt:1550`).
- A non-zero compression unit on a sparse, uncompressed attribute (NTFS-VAL-DATA-008): `unobserved`. Witness: ntfs-3g uses the unit for sparse attributes too (`ntfs-3g:attrib.c:381-386`).

## check: compressed files, LZNT1 [NTFS-VAL-COMPRESS-001, NTFS-VAL-COMPRESS-002, an unknown case, NTFS-VAL-COMPRESS-003, an unknown case, NTFS-VAL-COMPRESS-004, NTFS-VAL-COMPRESS-005, an unknown case, NTFS-VAL-COMPRESS-006, NTFS-VAL-COMPRESS-008, an unknown case, NTFS-VAL-COMPRESS-009, an unknown case]

- documented: applications see only uncompressed data (`win32:desktop-src/FileIO/file-compression-and-decompression.md:19`). So NTFS-VAL-COMPRESS-001, NTFS-VAL-COMPRESS-002, an unknown case, NTFS-VAL-COMPRESS-003, an unknown case, NTFS-VAL-COMPRESS-004, NTFS-VAL-COMPRESS-005, an unknown case, NTFS-VAL-COMPRESS-006 and an unknown case must read as the original content, if the form is one Windows writes.
- documented: compression works on 16-cluster units; a unit that compresses is stored in fewer clusters with an LCN of -1 extent for the rest (`ms-fscc:ms-fscc.txt:1550`). A unit that saves no cluster is stored uncompressed (`ms-fscc:ms-fscc.txt:2797-2815` 2.4.9 ClusterShift).
- documented: compression is not supported above 4 KiB clusters (`ms-fsa:ms-fsa.txt:4038`, `web:kb-q140365.txt:76`); on such volumes the flag cannot be set (bears on NTFS-VAL-COMPRESS-006 only for small clusters).
- documented: a compressed folder gives new files the compressed attribute (`ms-fsa:ms-fsa.txt:1622`); a folder reports LZNT1 from its attribute alone (`:3211-3215`). NTFS-VAL-COMPRESS-008: no index compression is described.
- `unobserved`: chunk headers, the split of back-reference bits, the early zero header (NTFS-VAL-COMPRESS-005), a partial last unit (an unknown case), a unit across two extents (an unknown case), compression unit 0 (an unknown case), flags 0x8001 (NTFS-VAL-COMPRESS-009), chunks that fill the unit with no terminator (an unknown case). MS-XCA holds the codec; it is not a reader rule.
- Witness: ntfs-3g reads through `ntfs_compressed_attr_pread` (`ntfs-3g:compress.c:769`), refuses a compression unit other than 4, also 0, with `EIO`, and refuses compression on volumes below 3.0 (`ntfs-3g:attrib.c:526-553`). ntfs3 decompresses in `ni_read_frame` (`ntfs3:frecord.c:2483 decompress_lznt`).

## check: LZNT damage [NTFS-CHK-COMPRESS-011, NTFS-INV-LZNT-002, NTFS-INV-LZNT-003, NTFS-INV-LZNT-004, an unknown invariant, NTFS-INV-LZNT-005, NTFS-INV-LZNT-006]

- windows-reader and chkdsk: `unobserved` for all seven. Documented only: what the compression states are (NONE or LZNT1; `ms-fscc:ms-fscc.txt:1325-1331` 2.3.18).
- Witness (NTFS-CHK-COMPRESS-011, NTFS-INV-LZNT-005): ntfs-3g `EIO` on a unit other than 4 (`ntfs-3g:attrib.c:537-553`).
- Witness (NTFS-INV-LZNT-002..an unknown invariant): ntfs3 returns `-EINVAL` on over-long output, bad back-reference or short chunk (`ntfs3:lznt.c:240-271,382-386`).
- Witness (NTFS-INV-LZNT-006): `unobserved` in this trace.

## check: deduplication reparse point [NTFS-VAL-REPARSE-005]

- documented: tag 0x80000013 belongs to the Data Deduplication filter and is interpreted server side only (`ms-fscc:ms-fscc.txt:519`); the original stream is replaced by a reparse point into the chunk store (`windowsserverdocs:WindowsServerDocs/storage/data-deduplication/understand.md:39`).
- documented: an open without `FILE_OPEN_REPARSE_POINT` of a file with a reparse tag fails at the object store with `STATUS_REPARSE` for a filter to handle (`ms-fsa:ms-fsa.txt:1680`).
- What a Windows without the dedup filter returns on read: `unobserved` (rules.md section 7 says the file is listed and reading it errors; that is the project's answer, not a document). Witness: ntfs3 marks the file deduplicated (`ntfs3:frecord.c:1878`).

## check: WOF compressed file, and WOF absent [NTFS-VAL-WOF-001, NTFS-VAL-WOF-003, NTFS-VAL-WOF-002, NTFS-VAL-WOF-003, NTFS-VAL-WOF-004, NTFS-VAL-WOF-005, an unknown case]

- documented: tag 0x80000017 is the Windows Overlay filter's, for WIMBoot or single-file compression, server side only (`ms-fscc:ms-fscc.txt:524`). The file provider is `WOF_PROVIDER_FILE`, available from a given release (`windows-driver-docs-ddi:wdk-ddi-src/content/ntifs/ns-ntifs-_wof_external_info.md`, field Provider).
- documented: without `FILE_OPEN_REPARSE_POINT` the open yields `STATUS_REPARSE` for the filter (`ms-fsa:ms-fsa.txt:1680`).
- With the filter present, contents, chunk table form (NTFS-VAL-WOF-003, NTFS-VAL-WOF-005), raw chunks (NTFS-VAL-WOF-004) and each algorithm (NTFS-VAL-WOF-001..NTFS-VAL-WOF-002): `unobserved` from documents. With the filter absent (NT4, Windows 2000, a stripped system): `unobserved`; `STATUS_REPARSE` going unhandled is the model, the error a caller sees is not stated.
- Witness: ntfs3 reads WOF only when built with `CONFIG_NTFS3_LZX_XPRESS`, else `-EOPNOTSUPP`; it accepts frame sizes 4K, 8K, 16K, 32K (`ntfs3:frecord.c:2332-2353`). ntfs-3g core has no WOF code; it needs an external reparse plugin (`ntfs-3g:src/ntfs-3g.c:110,150`) and otherwise reports "unsupported reparse tag" (`:217`).

## check: WOF damage [NTFS-CHK-WOF-006, NTFS-GRD-WOF-007]

- windows-reader and chkdsk: `unobserved`. No Microsoft document among the sources gives the reparse data layout checks or the chunk table checks.

## check: data run and size damage [NTFS-GRD-DATA-015, NTFS-GRD-DATA-016, an unknown invariant, NTFS-GRD-DATA-017, NTFS-GRD-DATA-018]

- windows-reader and chkdsk: `unobserved` for all five. Documented only: the mapping pairs end with 0 (`attribute-record-header.md:261`) and `AllocatedLength` is a multiple of the cluster size (`:215`).
- Witness: ntfs3 rejects runs beyond the volume bitmap (`ntfs3:run.c:1133`), bad run encodings (`run.c:1026-1135`), and `ValidDataLength > FileSize > AllocatedLength` (`ntfs3:record.c:346` and the lines after it).

## check: update sequence array (fixups) [NTFS-VAL-RECORD-001, NTFS-VAL-RECORD-002, an unknown case, NTFS-DMG-RECORD-010, NTFS-GRD-RECORD-011]

- documented: the last USHORT of each 512-byte stride is saved in the array and replaced by the sequence number; on read the numbers are compared and then restored; a mismatch means an incomplete transfer (`win32:desktop-src/DevNotes/multi-sector-header.md:67-71`). What NTFS does after a mismatch is `unobserved`.
- documented: the array ends before the last USHORT of the first sector; it has (size / 512 + 1) USHORTs (`multi-sector-header.md:50,73`). The page calls `UpdateSequenceArraySize` a number of bytes; it is a count of words (erratum, rules.md section 7). The stride is 512 regardless of sector size (`:67`), covering NTFS-VAL-RECORD-001, NTFS-VAL-RECORD-002 and an unknown case.
- NTFS-DMG-RECORD-010 (torn) and NTFS-GRD-RECORD-011 (bad offset or count): outcome `unobserved`.
- Witness: ntfs-3g fails with `EINVAL` on a bad offset/count and `EIO` on a torn stride, stamping `BAAD` in memory (`ntfs-3g:mst.c:67-135`). ntfs3 returns `-E_NTFS_CORRUPT` for bad offset/count; for a torn stride it still restores and continues with the record marked dirty (`ntfs3:fsntfs.c:174-210`, `ntfs3:record.c:139-168`). The two witnesses disagree on torn records.

## check: record header versions and layout [NTFS-VAL-RECORD-003, an unknown case, an unknown case, NTFS-GRD-RECORD-012, NTFS-INV-REC-006]

- documented: the first attribute starts at `FirstAttributeOffset` (`win32:desktop-src/DevNotes/file-record-segment-header.md:75-78`), covering an unknown case. The structure is valid for 3.0 and 3.1 (`:127`); the 1.2 header (NTFS-VAL-RECORD-003) and the record-number field are not in it: `unobserved`.
- an unknown case (remnants after the end marker): no document names the end marker or used size: `unobserved`. Witness: ntfs3 stops at `ATTR_END` within `used` (`ntfs3:record.c:245-255`).
- NTFS-GRD-RECORD-012, NTFS-INV-REC-006: windows-reader and chkdsk `unobserved`. Witness: ntfs-3g checks allocated size, used size, attribute alignment and offsets (`ntfs-3g:mft.c:235-312`); ntfs3 checks `used <= total` and the first offset (`ntfs3:record.c:212-218`) and `total` equal to the record size (`ntfs3:record.c`, after label `ok` in `mi_read`). Stored record number against position (NTFS-INV-REC-006): no witness line read.

## check: record signature and never-used records [NTFS-VAL-RECORD-005, NTFS-INV-REC-003]

- documented: the signature is "a convenience"; a file record carries "FILE" (`multi-sector-header.md:43`, `file-record-segment-header.md:50`). What Windows does with zero records or another signature: `unobserved`.
- Witness: ntfs-3g refuses a record without the FILE magic (`ntfs-3g:mft.c:244-246`). All-zero records that nothing references are never read by a tree walk (inference, not a citation).

## check: in-use flag, flag bits, extension records [NTFS-VAL-RECORD-004, NTFS-VAL-RECORD-006, NTFS-VAL-RECORD-009]

- documented: flags 0x0001 in use and 0x0002 file name index present (`file-record-segment-header.md:89-92`); `BaseFileRecordSegment` is 0 in a base record and otherwise refers to it (`:105`). Flags 0x0004 and 0x0008 (NTFS-VAL-RECORD-009) are not documented: `unobserved`.
- NTFS-VAL-RECORD-004 (freed record with old names and data): that a listing does not show it is `unobserved` as a document claim; the sequence number is incremented when a record is freed (`:64`).
- NTFS-VAL-RECORD-006: an extension record's attributes are reached through the base record's attribute list (`win32:desktop-src/DevNotes/attribute-list-entry.md:103`).
- Witness: ntfs3 enumerates no attributes of a record not in use (`ntfs3:record.c:221`).

## check: file references and sequence numbers [NTFS-VAL-RECORD-007, NTFS-INV-REC-005, NTFS-GRD-RECORD-013]

- documented: a reference is a 32+16 bit record number and a 16-bit sequence number; 0 is reserved (`win32:desktop-src/DevNotes/mft-segment-reference.md:27-57`). A reference whose sequence number does not match the record's "is incorrect and probably obsolete" (`file-record-segment-header.md:64`). What the reader returns then: `unobserved`.
- NTFS-GRD-RECORD-013 (record number past `$MFT`): `unobserved`.
- Witness: ntfs3 fails a mismatched sequence with `-EINVAL` and a free record with `-ESTALE` (`ntfs3:inode.c:85-93`); ntfs-3g fails a mismatch with `EIO`, and skips the check when the reference's sequence is 0 (`ntfs-3g:mft.c:379-383`).

## check: attribute record bounds, order, form, duplicates [NTFS-GRD-ATTR-006, NTFS-GRD-ATTR-007, NTFS-GRD-ATTR-008, an unknown invariant, NTFS-INV-ATTR-004, NTFS-INV-ATTR-005, NTFS-INV-ATTR-006]

- documented (form only, no outcome): record lengths are rounded to 8 (`attribute-record-header.md:91,246`); form codes 0 and 1 (`:102-105`); no two attributes of a file have the same type, name and lowest VCN (`attribute-list-entry.md:123`, bears on NTFS-INV-ATTR-005).
- windows-reader and chkdsk outcomes: `unobserved` for all seven.
- Witness, ntfs3 `mi_enum_attr`: rejects a descending type order (`ntfs3:record.c:261`), an unaligned or over-long size, bad name/value offsets, a form code above 1 (`record.c:257-300`). Equal-type name order and duplicate unnamed `$DATA` are not checked there. It returns nothing further from the record.

## check: attribute types beyond the structure page and 1.2 types [NTFS-VAL-ATTR-002, NTFS-VAL-ATTR-003]

- documented: the type table lists 0x10 to 0xC0 only; `$LOGGED_UTILITY_STREAM` is absent (`attribute-record-header.md:68-82`). Windows behaviour with 0x100: `unobserved` (rules.md records the 1.2 meaning of 0x40 and 0xC0 from a non-Microsoft source).
- NTFS-VAL-ATTR-003: `unobserved`; a 1.2 volume read by a later Windows is a Phase 2 observation. Witness: ntfs3 accepts types up to 0x100 in steps of 0x10 (`ntfs3:record.c:257`).

## check: attribute list form and use [NTFS-VAL-ATTRLIST-001, NTFS-VAL-ATTRLIST-002, NTFS-VAL-ATTRLIST-003, an unknown case, NTFS-VAL-ATTRLIST-004, NTFS-VAL-ATTRLIST-005, NTFS-VAL-ATTRLIST-006, NTFS-VAL-ATTRLIST-002]

- documented: the list gives each attribute and the record holding it (`attribute-list-entry.md:55,103`); entries are quadword aligned, ordered by type code then name; no two share type, name and lowest VCN (`:123`). `RecordLength` covers the structure and the name (`:75`), `AttributeNameOffset` is called "Reserved" (`:89`), which conflicts with its use for the name (NTFS-VAL-ATTRLIST-006). `LowestVcn` is non-zero only for later extents (`:96`).
- documented: sizes in a non-resident header are not valid when `LowestVcn` is not 0 (`attribute-record-header.md:215-229`), covering NTFS-VAL-ATTRLIST-004. Attributes that do not fit go to other records (`:248`).
- documented (practical report): a file so fragmented that `$DATA` is not all in the base record fails to load from the boot loader (`web:kb-q155892.txt:30-31`). This concerns NTLDR, not the file system driver.
- NTFS-VAL-ATTRLIST-001, NTFS-VAL-ATTRLIST-002, an unknown case, NTFS-VAL-ATTRLIST-005, NTFS-VAL-ATTRLIST-002: windows-reader behaviour on placement, order by record number, instance matching and bytes after the list: `unobserved`; a list of this form that Windows writes must read back whole.
- Witness: ntfs3 loads the list to the attribute's size and steps by each entry's size, stopping on a bad one (`ntfs3:attrlist.c:46,137-170`).

## check: attribute list damage [NTFS-INV-LIST-001, NTFS-GRD-ATTRLIST-007, NTFS-INV-LIST-003, NTFS-GRD-ATTRLIST-008, NTFS-INV-LIST-005, an unknown invariant]

- windows-reader and chkdsk: `unobserved` for all six (only the ordering rule of `attribute-list-entry.md:123` is documented, bearing on an unknown invariant).
- Witness (NTFS-GRD-ATTRLIST-007): ntfs3 ends enumeration on an entry shorter than the minimum or past the list size (`ntfs3:attrlist.c:157-170`).
- Witness (NTFS-INV-LIST-001, NTFS-INV-LIST-003): ntfs3 loads the named record through `ni_load_mi_ex` and looks the attribute up (`ntfs3:frecord.c:150,201,281-320`); its error on a stale or foreign record was not traced: `unobserved`.
- Witness (NTFS-GRD-ATTRLIST-008, NTFS-INV-LIST-005, an unknown invariant): not traced: `unobserved`.

## check: $MFT layout and metadata files [NTFS-VAL-MFT-001, NTFS-VAL-MFT-002, NTFS-VAL-MFT-003, a removed case (the metadata files in the reserved ...), an unknown case, NTFS-VAL-MFT-004]

- documented: every file has at least one MFT entry, including `$MFT` itself; freed entries are reused and the MFT does not shrink (`win32:desktop-src/FileIO/master-file-table.md`). Fragmentation of the MFT is described there; the forms of NTFS-VAL-MFT-001..NTFS-VAL-MFT-003 have no reader rule and must read if Windows writes them.
- a removed case (the metadata files in the reserved ...), an unknown case: whether Windows lists the metadata names or records 12-15: `unobserved`.
- NTFS-VAL-MFT-004 (allocated or data size above initialised size): `unobserved`; no reader of the records past it is described.
- Witness: ntfs3 loads `$MFT`'s extents after the first from records reachable through the runs already mapped (`ntfs3:super.c:1457-1506`); ntfs-3g limits record reads to the initialised size (`ntfs-3g:mft.c:98-103`).

## check: $MFTMirr use [an unknown case, NTFS-DMG-MFT-008, NTFS-GRD-MFT-009]

- documented (Windows Server 2003 era): `$MFTMirr` duplicates the first four records or the first cluster of `$MFT`, whichever is larger; if records in that range are corrupted or unreadable NTFS finds the mirror through the boot sector and uses its information (`web:ntfs-how-works.txt:522`). Windows 2000: if the first record is corrupted NTFS reads the second record to find the mirror (`web:w2k-ntfs.txt:134`). The two texts differ on how the mirror is found.
- NTFS-DMG-MFT-008: documented as above (mirror used); what "corrupted" includes (a torn or wiped record) and whether current builds repair it: `unobserved`.
- an unknown case (mirror stale, `$MFT` sound): from the text above the mirror is read only on damage, so the `$MFT` content should be returned; not stated outright: `unobserved`.
- NTFS-GRD-MFT-009 (extent of `$MFT` mapped only by itself): `unobserved`.
- Witness: ntfs-3g compares the mirrored records with `$MFT` at mount and fails the mount on a difference (`ntfs-3g:volume.c:1008-1056`), also checking the mirror LCN against the boot sector (`:475-478`). ntfs3 loads `$MFTMirr` to size it and writes it (`ntfs3:super.c:1412-1423`, `ntfs3:fsntfs.c:875`); no fallback read was found in the lines read.
