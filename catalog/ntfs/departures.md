# NTFS: where readers depart from the right answer

The right answer follows the order of truth (conventions.md section 5): written, defined, agreed, single. Server 2025 is the reference reader, build 26100.32230. Sources: `expect.tsv`, the manifests, `readers.tsv` and the value lines of the observations. The outside-reader notes below come from the reads taken after a mount; the reads of the stored bytes by The Sleuth Kit, libfsntfs, ntfs-3g and ntfs3, and what each confirms, are in `readers.tsv` and `confirmed.tsv`.

## Server 2025

| Fixture | Server 2025 gives | Right | Which, by what |
|---|---|---|---|
| ntfs-grd-name-018 | lists a name with a slash | name not listed, error | manifest; defined: NTFS-GRD-NAME-018 (MS-FSCC 2.1.5.2 (ms-fscc.txt:735): a slash is not legal in a name) |
| ntfs-chk-wof-006 | 20480 zeros through the reparse point | read error | manifest; defined: NTFS-CHK-WOF-006 (Microsoft's list of the four algorithms); the zeros are the lenient answer |
| ntfs-grd-wof-007 | fails the read (error 4448), only in content_through_reparse | error on the file | manifest; agreed: NTFS-GRD-WOF-007 (rests on code with no common origin for the chunk offsets: ntfs3 frecord.c:2391 and Linux fs/ntfs wof.c:355) (Server agrees in substance) |
| ntfs-val-volume-002 | the first 32 characters of the label | both right (`also`): these, or all 128 | manifest; written by ntfslabel; ms-fscc.txt:4236 gives the query 32 |
| ntfs-val-lnx-reparse | junction with the print name first: ERROR_INVALID_REPARSE_DATA (REP-001) | both right (`also`): this error, or the target `\??\C:\target` (the substitute name) | manifest; no case asks for it: no writer makes this order, the substitute name is what was written and what MS-FSCC 2.1.2.5 finds by its offset |
| ntfs-val-lnx-reparse | file with surrogate tag 0xA0000019 cannot be opened (NTFS-VAL-REPARSE-008) | both right (`also`): this error, or an empty file with the tag and data as written | manifest; no case asks for it: no writer here sets the tag |
| ntfs-val-lnx-reparse | the symbolic link of WSL is a file with the tag, without a target (NTFS-VAL-REPARSE-004) | both right (`also`): this, or a link with its target | manifest; written |
| ntfs-dmg-boot-008 | refuses the cut volume | an error for what lies behind the cut, the rest reads; a refusal passes, as every entry of the disk is a fault | manifest; written: the bytes before the cut are those of ntfs-val-lnx-base |
| ntfs-val-srv-compressed | no sparse attribute on NTFS-VAL-COMPRESS-010 d.bin | both right (`also`): this, or the attribute: 0x200 is stored, libfsntfs and the job report it | manifest; written and defined: NTFS-VAL-COMPRESS-010 |
| ntfs-val-srv-encrypted | ERROR_ACCESS_DENIED for encrypted streams (NTFS-VAL-DATA-012) | an error or a mark, never bytes | both right |

Not case departures: on a volume with an empty root the listing returns ERROR_FILE_NOT_FOUND for it (`ntfs-val-mft-003`, `ntfs-lnx-base-c512`), which makes the observed word of MFT-003 error-on-access while the case reads as written. Server 2025 also refuses to write a symbolic link with an empty print name (error 4392), which the record of NTFS-VAL-REPARSE-003 describes.

## Questions: answers that look fitted to a reader

Listed only; nothing was changed.

1. The rows "the record's rule makes the object corrupt, and Windows Server 2025 reports an error for it" (NTFS-GRD-DATA-017, INFO-001, INFO-002, LZNT-001, REP-001, IDX-005, IDX-006, IDX-008, LIST-001 to LIST-005, ATTR-001 to ATTR-004, ATTR-006, REC-001 to REC-007): the rule gives "corrupt", but error on access rather than refusal of the volume is the server's choice.
2. Rows that only the record's rule refuses, with no wrong reader that proves them (manifest `unproven: choice`): NTFS-GRD-NAME-018. Windows Server 2025 reads it with no error.

## Other readers

One line per fixture and reader: the first differing field (count; other fields counted after it), Server 2025's value and the reader's. "No difference seen" means the reader reported none for that value; it may not give the value at all.

### Linux ntfs3

- ntfs-val-ea-004: eas of `/cases/NTFS-EA-001/subject` (1x): Server `{'A': '769a4e6d0003189c7…2527ec94b0f86d277f51ca'}`, ntfs3 `{'A': '769a4e6d0003189c7…f51ca', 'BB': '769a4e6d0`. Right: Server (defined: MS-FSCC, the entry with 0 is the last one).
- ntfs-chk-compress-011: error: Invalid argument of `/cases/NTFS-LZNT-001/subject` (1x): Server `None`, ntfs3 `Invalid argument`. Right: error-on-access (single: the rule of NTFS-CHK-COMPRESS-011).
- ntfs-val-lnx-names: missing of `/cases/NTFS-NAME-006/s_\ud801.txt` (1x; also error: No such file or directory 1): Server `there`, ntfs3 `None`. Right: Server (written: the build's commands or edit base); no difference seen in libfsntfs.
- ntfs-val-info-003: Server reads the volume, ntfs3 does not read it. Right: the manifest's reads-as-valid.
- ntfs-val-index-008: refused system.ntfs_security: No such file or directory of `/` (58x): Server `None`, ntfs3 `No such file or directory`. Right: Server (agreed: no difference seen in sleuthkit).
- ntfs-dmg-mft-008: Server reads the volume, ntfs3 does not read it. Right: the manifest's reads-as-valid.
- ntfs-chk-wof-006: content of `/cases/NTFS-WOF-001/subject` (1x): Server `e3b0c44298fc1c149afbf4c8…649b934ca495991b7852b855`, ntfs3 `a hole at 0 is not zero`. Right: the manifest's answer for this path (errors; the record's rule or written, expect.tsv).
- ntfs-grd-wof-007: content of `/cases/NTFS-WOF-001/subject` (1x): Server `{'read': 'WIN32_4448'}`, ntfs3 `9a215b1c5c3ecd19c07f6e36…84e67cea57e18b56388ca325`. Right: the manifest's answer for this path (errors; the record's rule or written, expect.tsv).
- ntfs-val-srv-encrypted: content of `/cases/NTFS-ATTR-002/subject` (4x): Server `None`, ntfs3 `error: Operation not supported`. Right: Server (written: the build's commands or edit base); no difference seen in none.

### The Sleuth Kit

- ntfs-val-lnx-base: missing of `/cases/NTFS-DATA-002/subject` (1x): Server `there`, sleuthkit `None`. Right: Server (written: the build's commands or edit base); no difference seen in libfsntfs, ntfs3.
- ntfs-chk-attr-004: missing of `/cases/NTFS-DATA-002/subject` (1x): Server `there`, sleuthkit `None`. Right: Server (written: the build's commands or edit base); no difference seen in libfsntfs, ntfs3.
- ntfs-val-data-004: missing of `/cases/NTFS-DATA-002/subject` (1x): Server `there`, sleuthkit `None`. Right: Server (written: the build's commands or edit base); no difference seen in libfsntfs, ntfs3.
- ntfs-val-info-004: missing of `/cases/NTFS-DATA-002/subject` (1x): Server `there`, sleuthkit `None`. Right: Server (written: the build's commands or edit base); no difference seen in libfsntfs, ntfs3.
- ntfs-chk-compress-011: content of `/cases/NTFS-LZNT-001/subject` (1x): Server `None`, sleuthkit `463018286b51754233d627c2…937435bbb863b0f6f7f98b47`. Right: error-on-access (single: the rule of NTFS-CHK-COMPRESS-011).
- ntfs-val-mft-004: missing of `/cases/NTFS-DATA-002/subject` (1x; also extra 1): Server `there`, sleuthkit `None`. Right: Server (written: the build's commands or edit base); no difference seen in libfsntfs, ntfs3.
- ntfs-dmg-mft-006: missing of `/cases/NTFS-DATA-002/subject` (1x): Server `there`, sleuthkit `None`. Right: Server (written: the build's commands or edit base); no difference seen in libfsntfs, ntfs3.
- ntfs-val-record-005: missing of `/cases/NTFS-DATA-002/subject` (1x): Server `there`, sleuthkit `None`. Right: Server (written: the build's commands or edit base); no difference seen in libfsntfs, ntfs3.
- ntfs-val-volume-004: missing of `/cases/NTFS-DATA-002/subject` (1x): Server `there`, sleuthkit `None`. Right: Server (written: the build's commands or edit base); no difference seen in libfsntfs, ntfs3.
- ntfs-val-index-004: extra of `/cases/NTFS-IDX-004/subject/faa…0208` (14x): Server `None`, sleuthkit `there`. Right: Server (written: the build's commands or edit base); no difference seen in libfsntfs, ntfs3.
- ntfs-val-index-005: extra of `/cases/NTFS-IDX-005/subject/n490xx…` (2x): Server `None`, sleuthkit `there`. Right: Server (written: the build's commands or edit base); no difference seen in libfsntfs, ntfs3.
- ntfs-val-volume-002: volume label: Server gives the first 32 characters, the reader all 128. Both right (`also`).
- ntfs-val-lnx-names: missing of `/cases/NTFS-NAME-005/ctl\x01x` (4x; also extra 3): Server `there`, sleuthkit `None`. Right: Server (written: the build's commands or edit base); no difference seen in libfsntfs, ntfs3.
- ntfs-val-lnx-reparse: btime of `/cases/NTFS-REP-001/subject` (2x; also mtime 2, ctime 2, atime 2, stored_links 2, object 2): Server `None`, sleuthkit `134430704760268227`. Both right (`also`).
- ntfs-val-srv-base: missing of `/cases/NTFS-DATA-005/subject` (1x): Server `there`, sleuthkit `None`. Right: Server (written: the build's commands or edit base); no difference seen in libfsntfs, ntfs3.
- ntfs-val-boot-001: missing of `/` (53x): Server `there`, sleuthkit `None`. Right: Server (written: the build's commands or edit base); no difference seen in libfsntfs, ntfs3.
- ntfs-dmg-mft-008: missing of `/` (50x): Server `there`, sleuthkit `None`. Right: Server (defined: Microsoft's text on the mirror; no outside program does it).
- ntfs-dmg-mft-010: missing of `/cases/NTFS-DATA-005/subject` (1x): Server `there`, sleuthkit `None`. Right: Server (written: the build's commands or edit base); no difference seen in libfsntfs, ntfs3.
- ntfs-dmg-record-010: missing of `/cases/NTFS-DATA-005/subject` (2x): Server `there`, sleuthkit `None`. Right: Server (written: the build's commands or edit base); no difference seen in libfsntfs, ntfs3.
- ntfs-val-srv-encrypted: content of `/cases/NTFS-ATTR-002/subject` (4x; also stream note 1): Server `None`, sleuthkit `56d0f2bccd50356a2a0c8f03…d301ae707ee22c340e25e18b`. Right: Server (written: the build's commands or edit base); no difference seen in none.
- ntfs-val-volume-003: volume label: the reader reports none where Server gives an empty one (round report r5). Right: no label stored, the same effect.
- ntfs-val-srv-names: extra of `/cases/NTFS-NAME-007/subject/\u4e00\u4e00…\udce4` (1x): Server `None`, sleuthkit `there`. Right: Server (written: the build's commands or edit base); no difference seen in libfsntfs, ntfs3.

### libfsntfs

- ntfs-val-info-004: index attributes of `/cases/NTFS-NAME-008/d1/a long link name.txt` (5x; also index mtime 5): Server `32`, libfsntfs `34`. Right: Server (written: the build's commands or edit base); no difference seen in sleuthkit, ntfs3.
- ntfs-chk-compress-011: missing of `/cases/NTFS-LZNT-001/subject` (1x): Server `there`, libfsntfs `None`. Right: error-on-access (single: the rule of NTFS-CHK-COMPRESS-011).
- ntfs-val-mft-003: Server reads the volume, libfsntfs does not read it. Right: the manifest's reads-as-valid.
- ntfs-val-lnx-reparse: missing of `/cases/NTFS-REP-006/subject/file.txt` (3x; also object 2, nlink 2, btime 2, mtime 2, ctime 2, atime 2, sd 2): Server `there`, libfsntfs `None`. Right: Server (written: the build's commands or edit base); no difference seen in sleuthkit, ntfs3.
- ntfs-val-info-003: btime of `/cases/NTFS-INFO-003/subject/ttop.bin` (1x; also mtime 1, atime 1, index btime 1, index mtime 1, index atime 1): Server `-9223372036854775808`, libfsntfs `9223372036854775808`. Right: Server (agreed: no difference seen in sleuthkit).
- ntfs-val-index-008: Server reads the volume, libfsntfs does not read it. Right: the manifest's reads-as-valid.
- ntfs-val-boot-001: 100 files of the 100-file folder missing (libfsntfs). Right: Server (written).
- ntfs-val-srv-cluster-8k: missing of `/cases/NTFS-IDX-002/subject/aa…0000` (60x): Server `there`, libfsntfs `None`. Right: Server (written: the build's commands or edit base); no difference seen in sleuthkit, ntfs3.
- ntfs-val-srv-compressed: attributes of `/cases/NTFS-LZNT-010/d.bin` (1x): Server `32`, libfsntfs `544`. Right: the manifest's answer for this path (attributes; written, expect.tsv).
- ntfs-dmg-mft-008: Server reads the volume, libfsntfs does not read it. Right: the manifest's reads-as-valid.
- ntfs-dmg-record-010: size of `/cases/NTFS-REC-001/subject` (1x; also object 1, nlink 1, btime 1, mtime 1, ctime 1, atime 1, content 1): Server `None`, libfsntfs `400`. Right: error-on-access (defined: the rule of NTFS-DMG-RECORD-010).
- ntfs-chk-wof-006: missing of `/cases/NTFS-WOF-001/subject` (1x): Server `there`, libfsntfs `None`. Right: the manifest's answer for this path (errors; the record's rule or written, expect.tsv).
- ntfs-grd-wof-007: content of `/cases/NTFS-WOF-001/subject` (1x): Server `{'read': 'WIN32_4448'}`, libfsntfs `error: pyfsntfs_file_ent…fer: unable to read data`. Right: the manifest's answer for this path (errors; the record's rule or written, expect.tsv).
- ntfs-val-srv-encrypted: content of `/cases/NTFS-ATTR-002/subject` (4x; also stream note 1): Server `None`, libfsntfs `56d0f2bccd50356a2a0c8f03…d301ae707ee22c340e25e18b`. Right: Server (written: the build's commands or edit base); no difference seen in none.
- ntfs-val-srv-reparse: size of `/cases/NTFS-REP-003/subject` (1x; also type 1, content 1): Server `None`, libfsntfs `0`. Right: Server (written: the build's commands or edit base); no difference seen in sleuthkit, ntfs3.
- ntfs-val-log-006: index mtime of `/cases` (1x; also index ctime 1): Server `134430868183205979`, libfsntfs `134430868183272293`. Right: Server (written: the build's commands or edit base); no difference seen in sleuthkit, ntfs3.

### Our own reader of the records (rawntfs.py; no outside program)

- ntfs-val-lnx-base: holes of `/cases/NTFS-DATA-002/subject` (1x): Server `[[65536, 163774464]]`, records `[[4096, 163835904]]`. Right: Server (written: the build's commands or edit base); no difference seen in sleuthkit, libfsntfs, ntfs3.
- ntfs-chk-attr-004: holes of `/cases/NTFS-DATA-002/subject` (1x): Server `[[65536, 163774464]]`, records `[[4096, 163835904]]`. Right: Server (written: the build's commands or edit base); no difference seen in sleuthkit, libfsntfs, ntfs3.
- ntfs-val-data-004: holes of `/cases/NTFS-DATA-002/subject` (1x): Server `[[65536, 163774464]]`, records `[[4096, 163835904]]`. Right: Server (written: the build's commands or edit base); no difference seen in sleuthkit, libfsntfs, ntfs3.
- ntfs-val-ea-004: index ea_size or tag of `/cases/NTFS-EA-001/subject` (2x): Server `0`, records `64`. Right: Server (defined: MS-FSCC, the entry with 0 is the last one).
- ntfs-val-info-004: index mtime of `/cases/NTFS-NAME-008/d1/a long link name.txt` (5x; also holes 1, index attributes 5, index allocated 1, index size 1): Server `134430622022663497`, records `135694656001234567`. Right: Server (written: the build's commands or edit base); no difference seen in sleuthkit, ntfs3.
- ntfs-chk-compress-011: compression of `/cases/NTFS-LZNT-001/subject` (1x; also allocated 1): Server `unknown_3`, records `lznt1`. Right: error-on-access (single: the rule of NTFS-CHK-COMPRESS-011).
- ntfs-val-mft-004: extra of `/GHOSTFIL` (1x; also holes 1): Server `None`, records `there`. Right: Server (written: the build's commands or edit base); no difference seen in sleuthkit, libfsntfs, ntfs3.
- ntfs-dmg-mft-006: holes of `/cases/NTFS-DATA-002/subject` (1x): Server `[[65536, 163774464]]`, records `[[4096, 163835904]]`. Right: Server (written: the build's commands or edit base); no difference seen in sleuthkit, libfsntfs, ntfs3.
- ntfs-val-record-005: holes of `/cases/NTFS-DATA-002/subject` (1x): Server `[[65536, 163774464]]`, records `[[4096, 163835904]]`. Right: Server (written: the build's commands or edit base); no difference seen in sleuthkit, libfsntfs, ntfs3.
- ntfs-val-volume-004: holes of `/cases/NTFS-DATA-002/subject` (1x): Server `[[65536, 163774464]]`, records `[[4096, 163835904]]`. Right: Server (written: the build's commands or edit base); no difference seen in sleuthkit, libfsntfs, ntfs3.
- ntfs-val-lnx-ea: index ea_size or tag of `/cases/NTFS-EA-001/subject` (2x): Server `0`, records `64`. Right: Server (written: the build's commands or edit base); no difference seen in sleuthkit, libfsntfs, ntfs3.
- ntfs-val-volume-002: volume label: Server gives the first 32 characters, the reader all 128. Both right (`also`).
- ntfs-val-lnx-reparse: size of `/cases/NTFS-REP-008/surr.bin` (1x; also object 2, nlink 2, stored_links 2, btime 2, mtime 2, ctime 2, atime 2, usn 2, case 1, links 2, sd 2, reparse 2, tag 2, target 1, print 1, compression 1, valid 1, allocated 1): Server `None`, records `0`. Both right (`also`).
- ntfs-val-data-008: holes of `/cases/NTFS-DATA-009/subject` (1x): Server `[[65536, 65536]]`, records `[[16384, 114688]]`. Right: Server (written: the build's commands or edit base); no difference seen in sleuthkit, libfsntfs, ntfs3.
- ntfs-val-info-003: btime of `/cases/NTFS-INFO-003/subject/ttop.bin` (1x; also mtime 1, atime 1, index btime 1, index mtime 1, index atime 1): Server `-9223372036854775808`, records `9223372036854775808`. Right: Server (agreed: no difference seen in sleuthkit).
- ntfs-val-index-008: Server reads the volume, records does not read it. Right: the manifest's reads-as-valid.
- ntfs-val-srv-base: object_id of `/cases/NTFS-IDX-007/three` (2x): Server `aa…bb…cc…`, records `aa…00…`. Right: Server (agreed: no difference seen in sleuthkit, libfsntfs, ntfs3).
- ntfs-dmg-mft-008: Server reads the volume, records does not read it. Right: the manifest's reads-as-valid.
- ntfs-dmg-mft-010: object_id of `/cases/NTFS-IDX-007/three` (2x): Server `aa…bb…cc…`, records `aa…00…`. Right: Server (agreed: no difference seen in sleuthkit, libfsntfs, ntfs3).
- ntfs-dmg-record-010: size of `/cases/NTFS-REC-001/subject` (1x; also object_id 2, object 1, nlink 1, stored_links 1, btime 1, mtime 1, ctime 1, atime 1, usn 1, links 1, sd 1, compression 1, valid 1, allocated 1): Server `None`, records `400`. Right: error-on-access (defined: the rule of NTFS-DMG-RECORD-010).
- ntfs-val-srv-encrypted: places of stream note of `/cases/NTFS-EFS-001/subject` (1x): Server `[4096, []]`, records `[4096, [[0, 934, 1]]]`. Right: Server (agreed: no difference seen in sleuthkit, libfsntfs, ntfs3).
- ntfs-val-srv-reparse: index ea_size or tag of `/cases/NTFS-EA-002/ea.txt` (2x): Server `24`, records `23`. Right: Server (written: the build's commands or edit base); no difference seen in sleuthkit, libfsntfs, ntfs3.
- ntfs-val-log-006: index mtime of `/cases` (1x; also index ctime 1): Server `134430868183205979`, records `134430868183272293`. Right: Server (written: the build's commands or edit base); no difference seen in sleuthkit, ntfs3.

### The writer's job log against Server 2025

Differences of the job model, not of a reader: it knows no `tool` steps, fillers, churn, WOF or deduplication (attrlist-split, dedup, encrypted, mft-fragmented, security-large, unclean-uncommitted, usn, volume-7g, wof), and it models a written reparse point as a plain file (reparse, NTFS-VAL-REPARSE-003). Not examined: the two names of NTFS-VAL-NAME-007 in `ntfs-val-srv-names` that the job does not have (the Sleuth Kit lists one extra there too). The one real difference is NTFS-VAL-COMPRESS-010 `d.bin` above.
