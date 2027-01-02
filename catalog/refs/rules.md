# Rules for `refs` records

**Version:** 4, 2027-01-02. **Record format:** version 6. **Changes:** 4 (2027-01-02): a mistake that a real reader has made counts as realistic; 4096-byte sectors twice; field edits of sound volumes (sections 1, 5 and 7). 3 (2027-01-01): Server 2016, 2019 and 2022 write, the outside readers have run, the view keys (sections 0, 2, 3 and 8). 2 (2027-01-01): the user's answers on readers and on older Windows (sections 0 and 2); what the observation disks showed of the log, of 1.2 and of checkpoints (sections 3 and 7).

A rule marked (user, date) or (coordinator, date) is not reopened by a worker or reviewer.

## 0. Run facts
- Sources: `catalog/refs/sources.json`, under `${CORPUS_SRC:-$HOME/.cache/corpus-src}/<name>/<version>`. Authority: `libfsrefs` stands for all published descriptions (`libfsrefs`, `forefst`, `linux-refs`, `openrefs`), class `reverse-engineered`: Microsoft publishes no description of the disk format.
- Cut-off: what Windows Server 2025 (build 26100.32230) writes itself, ReFS 3.14 and, by `format /FS:ReFSv1`, 1.2; and what Server 2016 (3.1), 2019 (3.4) and 2022 (3.7) write, alone or on a volume that Server 2025 then upgraded (user, 2027-01-01, relayed by the coordinator). 1.1 and the versions of preview releases are out. Disks that others made are compared with, never taken into the set.
- Variants: 3.14 is meant where a record says nothing. Cases of 1.2 are in the area `OLDV1`, and nowhere else. The layouts of 3.1 and 3.4 are in `OLDV3`; a form that only an older version writes of one structure is in that structure's area.
- Areas: the fifteen of `areas.tsv` (coordinator, 2027-01-01). A topic belongs to the structure it is about: a named stream's content and a snapshot to `STREAM`, a clone to `DATA`, an unknown reparse tag to `LINK`, a page's checksum to `CHECKSUM`, a lost page to the structure it held.

## 1. Scope
- What is valid, in this order, and each record names its basis: what the job wrote (`written`); what the published descriptions say, two of different origin agreeing, or what Microsoft's MS-FSCC and MS-FSA say of behaviour (`defined`); what Windows Server 2025 shows, as the original program (`agreed` only when a second program says so too; before that a row in `gaps.tsv`).
- Witnesses are not fully independent: `linux-refs` and `forefst` both say that they also studied Microsoft's driver. We do not.
- Does the original program accept more than the descriptions say? It reads through lost copies without a word (section 3). Nothing else is known.
- Out, listed in `candidates.tsv`: forms known only from preview versions (3.5 as a format default, XXH64 checksums) (coordinator, 2027-01-01); reading or decrypting EFS files; Data Deduplication's chunk store, beyond how such a file is listed if at all; Storage Spaces; tiering, SMR layouts; the change journal; deleted files; the inside of LZ4 and ZSTD streams; what each kind of log record holds.
- 4096-byte sectors are a setting, with one case on 3.14 and one on 1.2, as a real reader that was right on each alone refused the two together (coordinator, 2027-01-02).
- A mistake that a released reader has made is realistic, whatever a judge says of it; the pointer names the place (coordinator, 2027-01-02).

## 2. Writers and readers
- Reference writer, reference reader and original program: Windows Server 2025, build 26100.32230 (`refs.sys` for 3.x, `refsv1.sys` for 1.x), with its `format.com` and `refsutil.exe`. Common writers: none in scope.
- Working system that reads valid images: the same Windows. `refsutil salvage` is a second program of the same maker: it reads 3.x without replay, refuses 1.2, and counts as one tool, never as an independent witness.
- Outside readers: linux-refs, OpenReFS and forefst, built and run only in a throwaway Linux machine without network (user, 2027-01-01, relayed by the coordinator). Linux-refs reads 1.2 and 3.1 to 3.14, upgraded volumes included, without replaying the log. OpenReFS and forefst give wrong content, without a word, on several forms: they confirm an answer where they return it, and their other results are findings about them.
- Attached read-only, Server 2025 refuses a disk of 3.1, mounts one of 3.4 and lists its folders but opens no file (`ERROR_FILE_NOT_FOUND`), and reads one of 3.7 in full. A writable mount upgrades all of them. So for the files of 3.1 and 3.4 the reading of a throwaway child counts, and for 3.7 the read-only one. A stored disk of an older version is never mounted for writing.
- One truth reader per format (user, 2027-01-02, relayed by the coordinator): Server 2025. Server 2016, 2019 and 2022 also read the disks that they wrote, read-only or, for a log, on a throwaway child. Their rows in `readers.tsv` (`windows-server-2016` and so on) are information only: they never decide, change or stand in for an answer.
- An answer that only Windows gives is said to be confirmed by Windows alone (`readers.tsv`, and a row `readers` in `gaps.tsv` where the lint asks for one).

## 3. Checker, log and reading
- Checker: none. `chkdsk` says only that ReFS needs no check. `refsutil triage` and `refsutil leak` have not been tried.

| Verdict | result |
|---|---|
| none | no checker, no mapping |

- **The log:** a volume that was not closed has one right answer, the volume after replay (as NTFS, SI-129; coordinator, 2027-01-01). Windows gives it on a writable child only; mounted read-only it lists the state before the logged work without a word, so that listing is never taken. Only Windows confirms the answer, with the job's list of finished steps; the records say so. An answer "the last checkpoint" is wrong, and is recorded apart from a refusal.
- A job lets file contents reach the disk before the steps that only the log holds.
- Reading: a volume that was closed is attached read-only. One that was not, or a broken one that Windows might repair, is read on a throwaway child. The stored image is hashed before and after. The listing gives the stored disk, never what the mount made of it; `storedview.py` compares the two, and `stored-view-ok.tsv` has the differences that are right.
- The log has 65536 blocks of 4 KiB at the disk sizes used, and goes round: the upper half of a record's number rises by one at each turn and at each mount. A torn record ends the replay there; the steps before it count.
- 1.2 keeps no redo log that a reader needs: after a power cut, read-only and writable mounts gave the same state, that of the checkpoint with the higher clock (seen twice). What was done after it is gone.

## 4. Keys and build host
- Option keys: `format:<option>`, `refsutil:<command>`, `fsutil:<command>`, `powershell:<cmdlet>`.
- Actions, not settings: everything done to one file (snapshot, clone, integrity, sparse flag, EA). Settings: what `format` is given, and `refsutil compression` with its format and chunk size.
- Build host: `corpus-server2025`, the machine of the NTFS catalog, no network. Smallest disks: 1152 MB (3.14, 4K clusters), 1280 MB (3.14, 64K), 768 MB (1.2, always 64K clusters).
- Closed writer: layouts are found on the built base by following the structures, never by a fixed offset except the ones named in section 5.

## 5. Field edits
- References: `sector 0 of the volume`; `the last sector of the volume`; `the superblock at cluster 0x1E`, `the superblock copy 2 (3) clusters before the end`; `the checkpoint slot 0 (1) named by the superblock`, `the checkpoint slot with the higher (lower) clock`; `root N of the newest checkpoint`; `the page that holds <row> of <table>`; `cluster k of the contents of <file>`; `the last log record`.
- Values: integers in decimal or `0x`, little-endian over the edit's size; bytes as hex pairs; `fill 0xNN`.
- Checksums that an edit can leave stale: the boot sector's 16-bit sum; the self-checksum of a superblock or checkpoint; the digest in the reference that points to a page, and so every digest up to the checkpoint; the digests of file data with integrity.
- Structures stored compressed: file data only.

## 6. Objects and granularity
- Objects: `volume`, `superblock`, `checkpoint`, `container`, `page`, `table`, `folder`, `name`, `file data`, `stream`, `snapshot`, `compressed container`, `file information`, `link`, `reparse point`, `checksum`, `log`, `version 1 volume`.
- One case per mistake, never per structure. Cluster size is a setting; it has one case (the other size), and a second only where a position moves. Ruled for 64 KiB clusters: the log in 4 KiB blocks and the four data digests per cluster are mistakes that a reader makes with every cluster position right, so each has its case beside the one in `BOOT`.

## 7. Format-specific rulings
**Broken forms are pruned before anything is written out.** Only these may become candidates of the classes DMG, GRD and CHK; every other broken rule is left out, since metadata is never written in place, each page is checksummed by the reference to it, and a lost page is the only realistic state:

| Structure | Kept | Why |
|---|---|---|
| boot sector | lost (copy whole); wrong name; unknown version; wrong 16-bit sum | read first, rewritten in place |
| superblock | first one lost (copies whole) | three copies |
| checkpoint | newest slot torn | the other slot is one clock older; on 3.14 both named the same trees on every disk seen, on 1.2 they can differ |
| doubled tables (object table, container table) | one copy lost, one case each at most | two copies, the reader must try both |
| page without a copy | one page of a folder lost; one page of a file's run table lost | the smallest thing fails |
| file data | one block lost under a checksum; one wrong digest over sound data, per kind | integrity streams: two cases at most outside `CHECKSUM` |
| metadata checksum | one wrong digest per kind that Server 2025 writes (CRC64, SHA-256) | rule book, class Check |
| compressed container | unknown compression format; one unit damaged | the smallest thing fails |
| log | last record torn; log area lost on an unclean volume | interrupted write |
| name | separator in a name | the one `escape` guard |
| image | cut off | any format |
| version 1 | newest checkpoint lost; one page lost | other layout, other way back |

- A sound volume by field edit needs the yes of Windows, which has to read the edited disk in full, and volumes known to have the form.
- No loop, wild pointer or impossible size: such a page would need right checksums up to the checkpoint, and no program is known to have written one.
- A lost copy that Windows repairs in silence is still damage with the answer `reads-as-valid` and `fails: none`; it keeps to the limit "one per structure that has a copy".
- An EFS file without a key is listed, and reading it gives an error (as NTFS). It is out here (encryption), with no case.

## 8. Scoped view keys

The lister (`.claude/skills/corpus-refs/machine/tool/Lister.cs`, run on Windows Server) writes the keys of `_shared/fixture.md` section 4 and these. Sizes, times and flags have two places: the common keys and `refs:attributes` are what the opened file says, `refs:index` is what the folder's listing says; they are never mixed. `bytes` of the volume is the volume's own size by its boot sector (by the copy, where the first is lost), also where Windows refused the volume or gave no number, and never the size of the partition or image. `refs:dirty` read on a writable child is the child's; such a volume has no free clusters and no `space`, since the mount changes them. The free clusters are Windows' word; with the reserved and the promised ones they are, on every 3.14 volume of the set that was read read-only, the free count that the volume itself stores, as our own reader finds it. No outside program was asked, and for 1.2 there is no second source. The same holds for the volumes of 3.4 and 3.7. The line of a 3.4 volume is Windows' answer about the read-only mount, its files are from the child. Windows reads a volume of 3.1 only on a child that it has upgraded: the version is then that of the boot sector of the stored disk, which `refs:from_disk` says, and the flags of the volume (`refs:volume_features`) are left out with the free clusters.

The registry (the engine's, one key a row; Source `reader` is the Windows lister):

| Key | Meaning | Kind | Encoding | Source |
|---|---|---|---|---|
| `refs:index` | Entry: what the folder's own row says: size, allocated, four times, attributes and ea_size or reparse_tag; the root has none | `object` | object | `reader` |
| `refs:short_name` | Entry: the 8.3 name of this name | `text` | name | `reader` |
| `refs:links` | Entry: all names of the object | `object` | list of paths | `reader` |
| `refs:path_raw` | Entry: the whole path as UTF-16 where a part of it is not valid UTF-16 | `text` | hex | `reader` |
| `refs:attributes` | Entry: the file attribute flags | `object` | list of names | `reader` |
| `refs:allocated` | Entry: allocated length of the unnamed stream | `number` | bytes | `reader` |
| `refs:valid_length` | Entry: valid data length of the unnamed stream | `number` | bytes | `reader` |
| `refs:streams` | Entry: per named stream size, allocated, runs, content | `object` | object by stream name | `reader` |
| `refs:snapshots` | Entry: per snapshot size, allocated, runs, content | `object` | object by snapshot name | `reader` |
| `refs:runs` | Entry: runs of the unnamed stream: first cluster of the file, cluster of the volume or -1, count | `object` | list of [vcn, lcn, count] | `reader` |
| `refs:security_descriptor` | Entry: the self-relative security descriptor | `text` | hex | `reader` |
| `refs:reparse` | Entry: reparse tag, data and print name | `object` | object | `reader` |
| `refs:need_ea` | Entry: names of the extended attributes marked as needed | `object` | list of names | `reader` |
| `refs:file_id` | Entry: the 128-bit file id, FOLDER:NUMBER | `text` | hex:hex | `reader` |
| `refs:integrity` | Entry: kind of the checksums of the file's data | `text` | none, crc32c, crc64 or sha256 | `reader` |
| `refs:case_sensitive` | Entry: a folder's case-sensitive flag | `text` | boolean | `reader` |
| `refs:version` | Volume: version by FSCTL_GET_REFS_VOLUME_DATA | `text` | major.minor | `reader` |
| `refs:dirty` | Volume: the dirty bit | `text` | boolean | `reader` |
| `refs:clusters` | Volume: total clusters | `number` | clusters | `reader` |
| `refs:free_clusters` | Volume: free clusters | `number` | clusters | `reader` |
| `refs:reserved_clusters` | Volume: clusters the running driver reserves | `number` | clusters | `reader` |
| `refs:promised_clusters` | Volume: clusters that files reserved, that read as zeros and that lie nowhere yet; Windows counts them as used | `number` | clusters | `reader` |
| `refs:cluster_size` | Volume: bytes per cluster | `number` | bytes | `reader` |
| `refs:resident_limit` | Volume: the longest content the running driver keeps in a record | `number` | bytes | `reader` |
| `refs:metadata_checksum` | Volume: kind of the checksums of pages | `text` | none, crc32c, crc64 or sha256 | `reader` |
| `refs:volume_errors` | Volume: what the server refused when asked about the volume, by call | `object` | object | `reader` |
| `refs:from_disk` | Volume: names of the keys whose value is not from Windows, which upgraded the copy that it read, but from the boot sector of the stored disk | `object` | list of keys | `dump` |
| `refs:file_system_name` | Volume: the name the running driver says | `text` |  | `reader` |
| `refs:longest_name` | Volume: the longest name the running driver says | `number` | UTF-16 units | `reader` |
| `refs:volume_features` | Volume: the flags the running driver says | `object` | list or object | `reader` |
| `refs:physical_sector_size` | Volume: physical sector size the running driver says | `number` | bytes | `reader` |
