# What the `refs` collection does not cover

Every form on disk that we know of and that has no image of its own, with the reason. Written by `candidates.py report` from `candidates.tsv`: change the table,
not this text. What makes a form a case, and what valid, damage, guard and check mean, is in `.claude/skills/_shared/case-rules.md`.

| Part | Forms |
|---|---|
| To become a case | 0 |
| Cannot be built | 8 |
| Not decided | 0 |
| Left out | 56 |

## Cannot be built

These would be cases, but we have no way to make the disk. The reason says what is missing.

### Other

- **boot volume of more than 2 TiB**: A volume whose number of sectors, or of clusters from 16 TiB on, needs more than 32 bits
  - Reason: Not made: every pass over such a volume reads 2 TiB, and the disks that carry a volume into the server have an MBR, which ends at 2 TiB. From 16 TiB on the image is larger than the largest file of NTFS and ext4 with 4 KiB clusters. No reader is known to have failed here
  - Mistake of a careless reader: A reader keeps the number in 32 bits, and its user gets no volume or a cut one
  - Where it comes from: forefst:docs/concepts/virtual_addressing.md:96
- **container pages of the real roots at high numbers**: A page of the container table, which is named by real cluster numbers, above cluster 0x10000
  - Reason: On every disk the pages lie below it, on the one of 12 GiB too (0xBE07 is the highest); no step is known that moves them up
  - Mistake of a careless reader: A reader tells real from virtual numbers by their size
  - Where it comes from: openrefs:librefs/node.c:1405
- **log already in the trees**: A volume that was switched off under load, whose trees already hold some of the changes behind the checkpoint's place in the log
  - Reason: On none of the log disks, two of them switched off after long churning, does a folder's own log number lie above that of the checkpoint
  - Mistake of a careless reader: A reader takes a row that is there already for damage
  - Where it comes from: forefst:docs/structures/mlog.md:445
- **log one name of several deleted**: One name of a file with two or three deleted after the newest checkpoint
  - Reason: Tried in the home folder and in another: Windows logs deleted rows and changed records as for any file, and not the operation 0x1D of the description
  - Mistake of a careless reader: A reader deletes the row of the name only and still shows the name among those of the file
  - Where it comes from: forefst:docs/structures/mlog_redo.md:114
- **log other kinds about table sets and extents**: Waiting operations of the kinds 0x0B, 0x1E, 0x24 and 0x26, which the driver knows for streams and snapshots
  - Reason: A snapshot with a later write gave the kinds 0x01 and 0x21, zeroed ranges 0x07 and 0x09, a large append 0x06, 0x08 and 0x1F; the four others came with none of them. Deleting a snapshot was not tried
  - Mistake of a careless reader: A reader skips them
  - Where it comes from: forefst:docs/structures/mlog_redo.md:115
- **name folder whose case flag went off while it holds twins**: A folder that told large from small letters, got two names that differ only in case, and had the flag switched off
  - Reason: Server 2025 refuses to switch the flag off while the folder holds such names (error 424, ERROR_CASE_DIFFERING_NAMES_IN_DIR)
  - Mistake of a careless reader: A reader goes by the flag, keeps names without regard to case, and loses one of the two
  - Where it comes from: linux-refs:fs/refs/refs_ns.c:887
- **stream long name kept through an upgrade**: A file of 3.1 or 3.4 with a named stream whose name has 250 letters, after the upgrade by Server 2025
  - Reason: A fault of Windows and not of a reader: after the upgrade Server 2025 says "file not found" for the file at every open, from 3.1 and 3.4 but not from 3.7, while OpenReFS and forefst still read it. The reference reader has no answer
  - Mistake of a careless reader: A reader does not find the file
  - Where it comes from: forefst:docs/attributes/NAMED_DATA.md:60
- **stream of 3.4 with a longer row**: A named stream of 3.4 with its content in the row, whose value is 8 bytes longer than head and content
  - Reason: The stream of refs-val-v34 has the exact length, and what makes some rows longer is not known
  - Mistake of a careless reader: A reader takes the length from the row
  - Where it comes from: forefst:analysis/errata.md:4961

## Left out

These were cases once, or say the same as another one. They stay here so that nobody adds them again.

### BOOT: boot sector and its copy

- **oldcopy**: Sector 0 of an upgraded volume is zero, and the copy in the last sector still says 3.4 while all structures are those of 3.14
  - Reason: judge A: no (Same root mistake (form taken from a version field), and it needs damage on an upgraded volume besides); judge B: no (A lost sector 0 is REFS-DMG-BOOT-004, where refusing is right; neither Windows nor linux-refs nor OpenReFS falls back to the copy, so no known reader meets the stale version in it.)
  - Mistake of a careless reader: A reader recovers from the copy, reads the checkpoint in the form of 3.4, and its user gets a crash or an empty volume instead of a refusal or the files
  - Same as: REFS-DMG-BOOT-004
  - Where it comes from: forefst:docs/concepts/redundancy.md:28; forefst:docs/concepts/version_evolution.md:246

### CHECKPOINT: superblocks and checkpoints

- **oldv1 v1newestlost**: The newer checkpoint of a volume of 1.2 is zero; the older one and its trees are whole
  - Reason: Same sentence (gives up on one bad checkpoint, no volume); rules.md allows it as a candidate but the rule book makes it one case (both judges)
  - Mistake of a careless reader: A reader looks at one checkpoint only or gives up, and its user gets no volume
  - Same as: REFS-DMG-CHECKPOINT-002
  - Where it comes from: linux-refs:fs/refs/refs_ckpt.c:278 refs_ckpt_read_which; linux-refs:fs/refs/refs_supb.c:48 list_off; linux-refs:fs/refs/tests/refs_v1x_test.c:731 RB_V1X_BAD_CKPT_NEW

### CHECKSUM: checksums of metadata and of file data

- **data data block lost under a checksum**: An integrity-stream file with one data cluster zeroed on disk.
  - Reason: a mismatch under a checksum is the case of class Check; Windows gives the same error 323 for both (o2, o3)
  - Mistake of a careless reader: Returns the stored bytes (zeros) as the file's content; the user gets silently wrong data.
  - Same as: REFS-CHK-CHECKSUM-004
  - Where it comes from: forefst:docs/concepts/integrity_streams.md:21; windowsserverdocs:WindowsServerDocs/storage/refs/integrity-streams.md:19; linux-refs:fs/refs/refs_stream.c:1095
- **data runs that carry data checksums**: An integrity-stream file with several runs whose rows are followed by one checksum per cluster (row length 24 + 4n, 8-byte aligned).
  - Reason: same sentence as the data digests inside the run rows
  - Mistake of a careless reader: Steps 24 bytes per row or reads checksum bytes as a run; the user sees wrong or cut content.
  - Same as: REFS-VAL-CHECKSUM-002
  - Where it comes from: forefst:docs/structures/extent_descriptors.md:54; forefst:docs/structures/extent_descriptors.md:101; forefst:docs/concepts/integrity_streams.md:59
- **oldv1 v1integrity**: A file of 1.2 with integrity: each run row is followed by a CRC-64 per 16 KiB block
  - Reason: Same sentence (run row taken for its usual length, cut or wrong file) (one of two judges; in doubt no case)
  - Mistake of a careless reader: A reader takes every run row for its usual length or expects the digests of 3.x, and its user gets a cut file or false errors
  - Same as: REFS-VAL-CHECKSUM-002
  - Where it comes from: linux-refs:fs/refs/refs_format.h:110 REFS_V1X_EXT_CSUM_TYPE; linux-refs:fs/refs/refs_format.h:114 REFS_V1X_IROOT_INTEGRITY_OFF; linux-refs:fs/refs/refs_stream.c:360 read_summary

### DATA: contents of files: resident, runs, holes, sizes, shared clusters

- **oldv1 v1 sparse file hole between runs**: Sparse file with data at the start and far out; the run rows have a gap in their VCNs
  - Reason: same sentence as the hole of 3.x
  - Mistake of a careless reader: Joins the runs in row order without looking at VCN; the user sees the later data at the wrong offset and a shorter file
  - Same as: REFS-VAL-DATA-004
  - Where it comes from: linux-refs:fs/refs/tests/refs_build_v1x.c:450 beta.bin; linux-refs:fs/refs/refs_stream.c:409 get_ext_v1x
- **oldv1 v1runpages**: A file of 1.2 with so many runs that the table in its record names 16 KiB pages which hold them
  - Reason: Same sentence (reads only the rows in the record, cut file) (both judges)
  - Mistake of a careless reader: A reader reads only the rows in the record, and its user gets a cut or wrong file
  - Same as: REFS-VAL-DATA-003
  - Where it comes from: linux-refs:fs/refs/refs_stream.c:345 layer_tree; linux-refs:fs/refs/tests/refs_build_v1x.c:221 stream_leaf
- **smallrun37**: Files of 30 and 600 bytes whose content stands in runs, as 3.7 never stores content in the record
  - Reason: judge A: no (The existing case already needs content in runs for a small file); judge B: no (Small content in a run, expected in the record because of its size, is the sentence of REFS-VAL-DATA-001.)
  - Mistake of a careless reader: A reader looks for small content in the record, and its user gets empty files
  - Same as: REFS-VAL-DATA-001
  - Where it comes from: forefst:docs/attributes/DATA.md:20
- **tree run table grown out of the file row**: A file map rooted inside the file row whose rows point at pages of their own (node level 1 or more)
  - Reason: same sentence as the file with a run table in pages of its own
  - Mistake of a careless reader: Reads the rows embedded in the file row as extents; user sees a badly fragmented file truncated, wrong or refused
  - Same as: REFS-VAL-DATA-003
  - Where it comes from: forefst:docs/structures/btree_node.md:146 the same descriptor heads embedded tables; forefst:docs/structures/extent_descriptors.md:201 extent records are a B+-tree node; linux-refs:fs/refs/refs_btree.c:187 read_root embedded

### DIR: folders as tables of entries

- **dir empty**: A folder with no entries: its table holds only the folder's own record
  - Reason: Same sentence (a non-name row taken for an entry); the own record is in every folder, and a demand for one entry is not realistic (both judges)
  - Mistake of a careless reader: A reader takes the folder's own record for an entry or demands one entry, and its user sees an invented name or an error
  - Same as: REFS-VAL-DIR-001
  - Where it comes from: linux-refs:fs/refs/refs_ns.c:639 refs_ns_list
- **oldv1 v1pagelost**: One leaf page of a folder of 1.2 is zero; the page has no copy
  - Reason: Same sentence (lost folder page, names missing without a word) (one of two judges; in doubt no case)
  - Mistake of a careless reader: A reader takes the zeros for a page without rows, and its user does not learn that names are missing
  - Same as: REFS-DMG-DIR-003
  - Where it comes from: linux-refs:fs/refs/refs_page.c:233 own_block_number; linux-refs:fs/refs/refs_page.c:554 refs_pageref_verify; linux-refs:fs/refs/tests/refs_v1x_test.c:742 RB_V1X_BAD_DIRPAGE

### LINK: hard links and reparse points

- **links37**: A folder of 3.7 whose moved and hard-linked files have name rows of 72 bytes, 12 fewer than in 3.14
  - Reason: judge A: yes; judge B: no (Expecting one fixed length of 84 bytes fails on the 72-byte rows of mixednames too; mixednames should stay.)
  - Mistake of a careless reader: A reader expects 84 bytes, and its user misses the linked and moved files
  - Same as: REFS-VAL-LINK-009
  - Where it comes from: forefst:docs/concepts/hard_links.md:292; linux-refs:fs/refs/refs_ns.c:22 REF_LEN; linux-refs:fs/refs/refs_ns.c:415

### LOG: redo log and its replay

- **checkpoint newest checkpoint without the optional area**: Volume not dismounted: the newest checkpoint has length 0 at CHKP+0x8C (no change journal position), the older may have one
  - Reason: every disk that was not closed has this form, so the cases of LOG meet it on the same disk; no reader is known that refuses it
  - Mistake of a careless reader: treats a checkpoint without that area as invalid and refuses the volume or falls back to the older one; the user sees no volume or a stale listing
  - Same as: REFS-VAL-LOG-001
  - Where it comes from: forefst:docs/structures/chkp.md:92; forefst:docs/structures/chkp.md:38; linux-refs:fs/refs/refs_ckpt.c:240
- **log34**: A volume of 3.4 that was not closed: the log behind the checkpoint holds records in the old form, and a move there is the whole record taken out of one folder and put into the other
  - Reason: judge A: no (A reader that applies the row operations as logged does not invent a reference, so the mistake is not realistic); judge B: no (The log says itself which row is taken out and put in, so inventing a name row is not a realistic mistake, and the old record form in a log is in log31, which should stay.)
  - Mistake of a careless reader: A reader replays a move as a name row that refers back to the old folder, and its user gets a name without a file
  - Same as: REFS-VAL-LOG-011
  - Where it comes from: forefst:docs/structures/mlog_redo.md:136; forefst:docs/concepts/file_ids.md:134
- **log37**: A volume of 3.7 that was not closed
  - Reason: judge A: no (The log has the same operations as 3.14, so nothing different is to be done); judge B: no (The same operations as in 3.14, so a reader has nothing different to do.)
  - Mistake of a careless reader: A reader replays logs of 3.14 only, and its user sees the older state
  - Same as: REFS-VAL-LOG-001
  - Where it comes from: forefst:docs/structures/mlog_redo.md:54

### OLDV1: structures of ReFS 1.x

- **oldv1 v1folderrow**: Name rows of subfolders in 1.2: 72 bytes with the folder's number first
  - Reason: Every 1.2 volume with folders has these rows and v1layout already needs them (one of two judges; in doubt no case)
  - Mistake of a careless reader: A reader takes the folder's number from the second place as in 3.x, and its user finds the subfolders empty or missing
  - Same as: REFS-VAL-OLDV1-001
  - Where it comes from: linux-refs:fs/refs/refs_ns.c:402 refs_ns_row_entry_ex; linux-refs:fs/refs/refs_format.h:67 REFS_V1X_REF_SIZE
- **oldv1 v1info**: File records of 1.2: the size stands at 0x40 of the standard information, where 3.x has it at 0x30, and 0x30 holds the file number
  - Reason: Every 1.2 file record has this layout and v1layout already needs it for sizes and contents (one of two judges; in doubt no case)
  - Mistake of a careless reader: A reader takes the size from the place of 3.x, and its user gets files of 1, 2, 3 bytes
  - Same as: REFS-VAL-OLDV1-001
  - Where it comes from: linux-refs:fs/refs/refs_record.c:66 record_v1x; linux-refs:fs/refs/refs_format.h:102 REFS_V1X_SI_SIZE_OFF; linux-refs:fs/refs/refs_format.h:101 REFS_V1X_SI_FILENO_OFF
- **oldv1 v1link**: Symbolic links of 1.2: the reparse tag stands at 0x64 of the standard information, where 3.x has it at 0x54
  - Reason: The same mistake as v1info, a field of the standard information taken from its place in 3.x, with another field; v1info should stay and can show a link too (one of two judges; in doubt no case); a link is on refs-val-v1-more
  - Mistake of a careless reader: A reader takes the tag from the place of 3.x, and its user sees an empty file
  - Same as: REFS-VAL-OLDV1-001
  - Where it comes from: linux-refs:fs/refs/refs_format.h:104 REFS_V1X_SI_REPARSE_OFF; linux-refs:fs/refs/refs_record.c:86 reparse_tag; linux-refs:fs/refs/refs_ns.c:408 ref_reparse_tag
- **oldv1 v1runs**: Files of 1.2 whose runs count 16 KiB blocks while the volume has 64 KiB clusters; a file of 30 bytes has a run too
  - Reason: Every 1.2 file with content has such runs and v1layout already needs them (one of two judges; in doubt no case)
  - Mistake of a careless reader: A reader multiplies by the cluster size or expects small contents in the record, and its user gets wrong bytes
  - Same as: REFS-VAL-OLDV1-001
  - Where it comes from: linux-refs:fs/refs/refs_format.h:107 REFS_V1X_EXT_VCN; linux-refs:fs/refs/refs_stream.c:417 get_ext_v1x; linux-refs:fs/refs/refs_stream.c:852 s->v1x
- **oldv1 v1upcase**: A volume of 1.2 that keeps its upper-case table in the volume table, with no objects 7 and 8
  - Reason: Every 1.2 volume lacks objects 7 and 8, so a demand for them already fails on v1layout (one of two judges; in doubt no case)
  - Mistake of a careless reader: A reader demands the objects of 3.x, and its user gets no volume or 'not found' for names in another case
  - Same as: REFS-VAL-OLDV1-001
  - Where it comes from: linux-refs:fs/refs/refs_upcase.c:165 load_v1x; linux-refs:fs/refs/refs_ns.c:186 dirkey_cmp_v1x; linux-refs:fs/refs/refs_format.h:78 REFS_V1X_SUPB_BLOCK

### OLDV3: structures of ReFS 3.1 to 3.7 that 3.14 no longer writes

- **layout37**: A volume of 3.7: the checkpoint gives the places of its 13 roots directly at 0x94 and each root reference is 104 bytes long, while file records are in the form of later versions
  - Reason: judge A: no (A reader that reads the 3.4 volume already takes the roots directly at 0x94 (3.4 to 3.10 have the same checkpoint form)); judge B: yes (Near layout34 and layout31, which have the old checkpoint too, but only 3.7 pairs it with the newer file records.)
  - Mistake of a careless reader: A reader takes the word at 0x94 for the place of a list, as in 3.14, and its user gets no volume
  - Same as: REFS-VAL-OLDV3-002
  - Where it comes from: forefst:docs/structures/chkp.md:31; forefst:docs/structures/chkp.md:40; linux-refs:fs/refs/refs_ckpt.c:133 parse_roots
- **mixed31**: A volume that says 3.14 and was 3.1 once: files that were not opened since keep the record type 0x110 with a page of their own for one run
  - Reason: judge A: no (A reader that knows type 0x110 and decides per record (mixed34) passes); judge B: no (The same mistake (record form taken from the volume's version) with another old type, which layout31 already makes the reader know; mixed34 should stay.)
  - Mistake of a careless reader: A reader that handles old records of 3.4 on a 3.14 volume does not know this type, and its user loses those files
  - Same as: REFS-VAL-OLDV3-001
  - Where it comes from: linux-refs:fs/refs/refs_format.h:336 REFS_SCHEMA_FILE_31
- **oldv3 written by a newer Windows without the upgrade**: A volume of 3.4 or 3.7 that Server 2025 wrote to with the upgrade switched off
  - Reason: No disk has the form, and it takes a setting in the registry that hardly anybody changes; rows of both forms on one volume are REFS-VAL-LINK-009 and REFS-VAL-OLDV3-003
  - Mistake of a careless reader: A reader takes the form of each row from the version of the volume
  - Same as: REFS-VAL-OLDV3-003
  - Where it comes from: forefst:docs/structures/mlog_redo.md:63
- **streamkept**: A volume of 3.14 that was 3.4 once: the named stream of 60000 bytes of an old file still stands in rows of pieces, beside a later stream whose row names a run
  - Reason: The pieces are REFS-VAL-STREAM-010 and the form that goes by the record is REFS-VAL-OLDV3-003, whose disk has such a file: its old stream in pieces beside a new one in runs
  - Mistake of a careless reader: A reader that goes by the version looks for runs, and its user loses the old stream
  - Same as: REFS-VAL-OLDV3-003
  - Where it comes from: forefst:docs/attributes/NAMED_DATA.md:60; forefst:docs/concepts/placement_and_residency.md:115

### STREAM: named streams and stream snapshots

- **stream snapsparse**: A snapshot of a sparse file, whose row carries the flags 0x9C000000 instead of 0x1C000000
  - Reason: The user sees the same thing (a snapshot taken for a named stream); this is another flag value of that mistake (one of two judges; in doubt no case)
  - Mistake of a careless reader: A reader compares the whole flag word, and its user sees the snapshot as a named stream or not at all
  - Same as: REFS-VAL-STREAM-008
  - Where it comes from: linux-refs:fs/refs/refs_attr.h:88; linux-refs:fs/refs/refs_attr.c:467; linux-refs:fs/refs/refs_attr.h:63

### TREE: metadata pages: nodes, rows, page references, object table and its copy

- **dir pages**: A folder whose table has a root page with references to several leaves
  - Reason: same sentence as the folder of three levels (both judges)
  - Mistake of a careless reader: A reader takes the rows of the root page for entries or reads only the first leaf, and its user misses names
  - Same as: REFS-VAL-TREE-001
  - Where it comes from: forefst:docs/structures/btree_node.md:161; forefst:docs/structures/btree_node.md:106; linux-refs:fs/refs/refs_ns.c:93
- **oldv1 v1levels**: A folder of 1.2 over several levels: inner rows hold 24-byte references to 16 KiB blocks
  - Reason: Same sentence (reads the root only); the 24-byte references are already needed by v1layout (both judges)
  - Mistake of a careless reader: A reader takes the references for the longer ones of 3.x or reads the root only, and its user misses names
  - Same as: REFS-VAL-TREE-001
  - Where it comes from: linux-refs:fs/refs/refs_btree.c:130 ref_size; linux-refs:fs/refs/refs_page.c:193 kidx_off; linux-refs:fs/refs/refs_format.h:73 REFS_V1X_IHDR_SIZE

### Other

- **boot container size zero in a volume of 3.14**: The boot sector of a 3.14 volume gives 0 as the bytes per container, as after a repair of both boot sectors
  - Reason: no writer leaves it: refsutil fixboot took the sector from the mirror when only one was damaged, and with both damaged it said 0, but the disk taken offline right after had the size in both sectors, filled in by the mount that fixboot itself makes. The form as 3.1 writes it is REFS-VAL-BOOT-003
  - Mistake of a careless reader: A reader divides by the field, and its user gets a crash or a refused volume
  - Where it comes from: linux-refs:fs/refs/refs_vbr.c:229 refs_vbr_parse
- **checksum integrity switched off after writing**: A file written under integrity, then Set-FileIntegrity $false (and the reverse on another): attribute and stream field disagree with what the extent rows carry
  - Reason: Windows rewrites all rows when integrity is switched, both ways: the two never disagree
  - Mistake of a careless reader: Decides from the attribute or stream field whether rows carry digests; user sees wrong data or a needless checksum error
  - Where it comes from: forefst:docs/concepts/integrity_streams.md:75 table field versus attribute; forefst:docs/structures/extent_descriptors.md:57 bit 0x80 per row
- **checksum metadata checksum is CRC64 NVME**: 4K volume: each page reference carries a CRC-64/NVME of the whole 16 KiB page
  - Reason: every 3.14 disk has it; a reader with another polynomial reads nothing at all
  - Mistake of a careless reader: Verifies with CRC64-ECMA-182 (as one description says) or over one cluster; user sees every page rejected and no volume
  - Where it comes from: forefst:docs/concepts/checksum_architecture.md:99 CRC-64/NVME; linux-refs:fs/refs/refs_ref.c:146 refs_pageref_verify
- **compress container format differs from the volume policy**: Data compressed with LZ4, after which the volume compression setting was changed to ZSTD (or off) without those containers being rewritten.
  - Reason: the format stands in each container's row, and a reader that reads the policy instead has been seen nowhere; the form is met by any disk that was compressed twice
  - Mistake of a careless reader: Picks the codec and unit from the volume-wide policy in the container table root instead of each container row: the older files fail or read as garbage.
  - Where it comes from: forefst:docs/concepts/compression.md:261; forefst:docs/concepts/compression.md:296
- **compress file with checksums in a packed container**: A file with integrity whose clusters lie in a packed container: its digests are over the unpacked bytes
  - Reason: No disk of the set has the form, and no reader is known to fail on it alone: the readers that fail on packed files fail on all of them
  - Mistake of a careless reader: A reader compares a digest with the packed bytes, and its user gets an error
  - Where it comes from: forefst:docs/concepts/compression.md:16
- **compress rewritten**: A file of which some clusters lie in a compressed container and others, rewritten and added since, in a plain one
  - Reason: Neither file nor run says that it is compressed, so no realistic reader can decide once per file (both judges)
  - Mistake of a careless reader: A reader decides once per file, and its user gets garbage for one of the two parts
  - Where it comes from: forefst:docs/concepts/compression.md:16
- **container virtual**: Cluster numbers in page references and file runs are virtual: the container table maps each container to another place on the disk, not in the order of the container numbers
  - Reason: every other 3.14 case needs it (one of two judges; in doubt no case)
  - Mistake of a careless reader: A reader takes the number for the disk cluster, or splits it at the wrong bit, and its user gets foreign bytes as file content or no volume
  - Where it comes from: forefst:docs/concepts/virtual_addressing.md:37 shift and mask; forefst:docs/structures/container_table.md:135 translation; linux-refs:fs/refs/refs_cont.c:309 refs_vlcn_map
- **data clone**: A file whose two runs name the same clusters, and a second file that shares clusters with a third
  - Reason: only a checker sees clusters named twice (both judges)
  - Mistake of a careless reader: A reader takes clusters that are named twice for damage, and its user gets a refusal or a file with a part missing
  - Where it comes from: windowsserverdocs:WindowsServerDocs/storage/refs/block-cloning.md:47; forefst:docs/structures/block_refcount.md:3; linux-refs:fs/refs/refs_refcount.c:5
- **data inrow**: A file of 2047 bytes whose content stands in its own record, with no run
  - Reason: every disk with a small file has it (one of two judges; in doubt no case)
  - Mistake of a careless reader: A reader looks only for runs, and its user gets an empty file or zeros
  - Where it comes from: forefst:docs/attributes/DATA.md:30; forefst:docs/attributes/DATA.md:52; linux-refs:fs/refs/refs_stream.c:1241
- **data runs cover clusters past the end of the file**: A file whose runs allocate more clusters than its size needs (preallocated, e.g. 5000 bytes in 1 MiB).
  - Reason: only the last, partly used cluster remains after closing: every file has it
  - Mistake of a careless reader: Takes the length from the runs or the allocated size; the user sees a longer file with trailing zeros or old bytes.
  - Where it comes from: forefst:docs/attributes/DATA.md:124; forefst:docs/structures/extent_descriptors.md:38
- **dir folders nested several levels**: Files in folders several levels deep; each folder is an object of its own, its name row holds only the object ID
  - Reason: every disk with a folder has this form; a reader that fails it reads nothing at all
  - Mistake of a careless reader: Looks for a child folder's entries inside the parent's table or row, or does not resolve the ID through the object table; the user sees subfolders empty or missing
  - Where it comes from: forefst:docs/structures/directory_entries.md:41; forefst:docs/structures/system_oids.md:39
- **dir sysobjects**: The object table holds tables that are no folder of the user (FS Metadata 0x520 and others, with the root as parent) beside the folders
  - Reason: every volume has it, and no realistic reader builds the tree from the object table (both judges)
  - Mistake of a careless reader: A reader builds the tree from the object table or the parent table instead of the names, and its user sees folders that Windows does not show
  - Where it comes from: forefst:docs/structures/system_oids.md:27; forefst:docs/structures/system_oids.md:84; forefst:docs/structures/system_oids.md:38
- **file data of Data Deduplication**: a file whose content Data Deduplication moved to its chunk store
  - Reason: needs a role in the guest; the store is a format of its own
  - Mistake of a careless reader: a file whose content Data Deduplication moved to its chunk store
- **file data of EFS files**: a file encrypted by EFS on 3.14
  - Reason: encryption is out of the corpus
  - Mistake of a careless reader: a file encrypted by EFS on 3.14
- **info attributes**: Files with the attribute bits hidden, system, read-only, offline, not indexed, no scrub (0x20000), pinned (0x80000) and unpinned (0x100000)
  - Reason: No realistic reader keeps only the low byte, and the common attributes are in it anyway. Hidden, system and read-only files are on refs-val-more, so that a wrong bit shows in its listing
  - Mistake of a careless reader: A reader keeps only the low byte of the attributes, and its user does not see the others
  - Where it comes from: forefst:docs/attributes/STANDARD_INFORMATION.md:40; forefst:docs/structures/directory_entries.md:261; ms-fscc:ms-fscc.txt:4286
- **info folder change time held twice with different values**: A subfolder whose metadata change time differs between its own record and its entry in the parent.
  - Reason: The two times differ on refs-val-log-turn (/churned), and the view has both: each is right for what was asked, so no answer is wrong
  - Mistake of a careless reader: Takes the change time from the folder's own record: the user sees another time than Windows shows.
  - Where it comes from: forefst:docs/attributes/STANDARD_INFORMATION.md:112; forefst:docs/attributes/STANDARD_INFORMATION.md:118
- **info size fields of a folder**: A folder with many files, whose record and parent entry carry their size fields.
  - Reason: the fields are 0 on every folder observed
  - Mistake of a careless reader: Shows the size or allocation of the folder's own tree as its length: the user sees a non-zero size where Windows shows none.
  - Where it comes from: forefst:docs/attributes/STANDARD_INFORMATION.md:43; forefst:docs/structures/directory_entries.md:259
- **info two security descriptors with the same hash**: Two files whose different descriptors have the same 32-bit hash, so their ids differ only in the upper (collision) half.
  - Reason: no writer makes it on purpose; two descriptors with one 32-bit hash would have to be searched for
  - Mistake of a careless reader: Looks the descriptor up by the low 32 bits only: one file shows the other file's permissions.
  - Where it comes from: forefst:docs/structures/security_descriptors.md:79; forefst:docs/structures/security_descriptors.md:88; forefst:docs/structures/security_descriptors.md:96
- **log loglost**: The log area of a volume that was not closed is zero; the checkpoint and the trees are whole
  - Reason: No realistic reader waits for or demands a record: zeros are simply the end of the log (one of two judges; in doubt no case)
  - Mistake of a careless reader: A reader waits for or demands a log record and its user gets a hang or no volume
  - Where it comes from: forefst:docs/structures/mlog.md:226; forefst:docs/structures/mlog.md:203; linux-refs:userspace/refs_log.c:80
- **log preview forms of 3.5 and XXH64**: forms known only from preview versions of Windows: 3.5 as the format default, XXH64 checksums
  - Reason: preview only (coordinator, 2027-01-01)
  - Mistake of a careless reader: forms known only from preview versions of Windows: 3.5 as the format default, XXH64 checksums
- **name no label**: A volume that was formatted without a label
  - Reason: A label of no letters is what most volumes have, and a reader that stops there is not realistic (both judges). The form is on refs-val-more
  - Mistake of a careless reader: A reader demands a label or invents one
  - Where it comes from: linux-refs:fs/refs/refs_volinfo.c:94
- **name path of more than 4096 bytes**: A file below 40 folders with long names
  - Reason: Not a matter of ReFS: each folder is an object of its own and nothing on the disk knows the path
  - Mistake of a careless reader: A reader builds the path in a fixed buffer
  - Where it comes from: forefst:docs/structures/directory_entries.md:29
- **name upper-case table of an older Windows**: A volume that Server 2016, 2019 or 2022 formatted, with the upper-case table of that time
  - Reason: The tables of 3.1, 3.4, 3.7 and 3.14 on the disks of the set are equal, byte by byte: there is nothing to tell apart
  - Mistake of a careless reader: A reader has the table of 3.14 built in
  - Where it comes from: linux-refs:fs/refs/refs_upcase.c:165
- **oldv1 older versions 1.1 and 3.1 to 3.13**: forms of 1.1 and of 3.1 to 3.13 that 3.14 does not have: longer checkpoint references, shorter keys, streams in the row up to 128 KiB, name rows of 72 bytes, moved files that keep number and folder
  - Reason: the forms of 3.1, 3.4 and 3.7 and of upgraded volumes have their own cases (REFS-VAL-OLDV3-001 to 003, BOOT-003, LINK-009, LINK-010, LOG-011, STREAM-010, STREAM-011, TREE-005); 1.1 is written by Windows Server 2012 only, which is not at hand, and 3.5 to 3.13 by previews and clients, which differ from the ones here in no form that we know of
  - Mistake of a careless reader: a reader that knows only the 3.14 layout gets no volume or wrong names and streams
  - Where it comes from: forefst:docs/structures/chkp.md:145
- **reparse tag at 0x50**: An old record with the tag's low half where later versions keep the length of the extended attributes
  - Reason: a record that is opened after the upgrade gets 0 there, and no content or name depends on it
  - Mistake of a careless reader: A reader shows a wrong length
  - Where it comes from: forefst:docs/attributes/STANDARD_INFORMATION.md:95
- **tree folder tree of two levels**: A folder whose table has an inner root page and leaf pages
  - Reason: same sentence as the folder over several pages
  - Mistake of a careless reader: Takes the rows of the root page for entries instead of following their page references; user sees missing or nonsense names
  - Where it comes from: forefst:docs/structures/btree_node.md:161 inner vs leaf; linux-refs:fs/refs/refs_btree.c:117 inner_child
- **tree key index entries with key distance**: A node with flag 0x8: the upper 16 bits of a key index entry are the row key minus the node base, not 0xFFFF
  - Reason: the upper half of an index entry is 0xFFFF or a distance on nearly every disk; a reader that takes all 32 bits fails on all of them, no form of its own
  - Mistake of a careless reader: Reads the entry as a 32-bit offset, or requires 0xFFFF there; user sees a fragmented file refused or crashes the reader
  - Where it comes from: forefst:docs/structures/btree_node.md:126 upper u16; forefst:docs/structures/extent_descriptors.md:215 node flags bit 0x8; linux-refs:fs/refs/refs_page.c:193 kidx_off
- **tree pages4**: Metadata pages of 16 KiB on a volume with 4 KiB clusters: each reference names four clusters, and the key index stands at the end of the last one
  - Reason: every 4 KiB volume has it and needs it (both judges)
  - Mistake of a careless reader: A reader takes a page for one cluster, and its user gets empty folders or no volume
  - Where it comes from: forefst:docs/structures/btree_node.md:6 one page per node; forefst:docs/structures/page_references.md:102 slots by cluster size
- **two checkpoints of different versions**: An upgrade that was cut off, with the boot sector and a checkpoint of different versions
  - Reason: 0.5 s after the first writable mount the boot sector and both checkpoints already say 3.14
  - Mistake of a careless reader: A reader refuses or mixes the two
  - Where it comes from: forefst:docs/concepts/version_evolution.md:246
