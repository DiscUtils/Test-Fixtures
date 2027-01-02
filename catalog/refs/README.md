# ReFS catalog

## Format

ReFS, the Windows Resilient File System: version 3.14 as Windows Server 2025 writes it, version 1.2 as the same Windows writes it with `format /FS:ReFSv1`, and the versions 3.1, 3.4 and 3.7 of Server 2016, 2019 and 2022, also after an upgrade by a newer Windows. Microsoft publishes no description of the disk format; the sources are four descriptions by others (`libfsrefs`, `forefst`, `linux-refs`, `openrefs`), class `reverse-engineered`, and what Windows showed on disks of our own. Each case in `cases.jsonl` is one on-disk form that a reader meets.

## Current as of

The versions that `sources.json` pins; Windows Server 2025, build 26100.32230.

## State

Every case has a disk. Each disk was read by Windows Server 2025 and given to three outside readers, `linux-refs`, OpenReFS and `forefst`; `readers.tsv` says what each returned for each case, `proof-kinds.tsv` which disks show the mistake of their case to a careless reader of our own. Every case has one class, which its ID names (`REFS-<CLASS>-<AREA>-<NNN>`): VAL valid, DMG damage, GRD guard, CHK check.

- **The right answer of a valid disk is what was written**, worked out from the steps in `jobs/`. Windows' reading has to equal it.
- **Disks that were not closed** (area `LOG`): the right answer is the volume after its log is replayed. Only Windows confirms the replay, and only on a writable copy; read-only it lists the older state without a word. The outside readers read the volume as Windows left it after the replay, which confirms the files and not the replay; for the long attribute lists of REFS-VAL-LOG-004 and -005 only `linux-refs` does.
- **Older versions**: a writable mount by a newer Windows upgrades the volume, so a disk is only ever mounted as a throwaway copy.

### Old and new Windows

Server 2025 is the one truth reader. The servers that wrote the older disks have read them too, for information only; they decide no answer. Server 2016 (build 14393.693) read `refs-val-v31` and `refs-val-v31-cut`, Server 2019 (17763.3650) `refs-val-v34`, Server 2022 (20348.587) `refs-val-v37`: read-only, and on a throwaway copy where the log had to be replayed. None of them changed the version.

- **Files: no difference.** Names, contents, holes, streams, snapshots, times, attributes, permissions, links, file numbers and places on the disk are the same as Server 2025 gives, and as written. That includes the replay of the log of 3.1.
- **Answers about the same disk that differ**, all of them the driver's and not the disk's:
  - `refs:valid_length`: the older servers mark no range of a file as valid (`FSCTL_QUERY_FILE_REGIONS`), so the value is 0 where Server 2025 gives the length.
  - `refs:case_sensitive`: the older servers give no value for a folder, Server 2025 gives false.
  - `refs:volume_features`: each driver names what it can do itself. Server 2025 adds stream snapshots and case-sensitive folders, for example.
  - `refs:metadata_checksum`: the older servers give none. The pages have CRC64.
- **The volume: no difference where both mount the stored disk.** For 3.4 and 3.7, version, clusters, free and reserved clusters and serial number are the same. Server 2025 reads 3.1 only on an upgraded copy, so its listing has no free clusters; for `refs-val-v31`, Server 2016's free and reserved clusters add up to the free count that the disk stores.
- **Read-only, Server 2025 reads less of the oldest disks:** it refuses 3.1, and of 3.4 it lists the folders but opens no file (`ERROR_FILE_NOT_FOUND`). The servers that wrote them read both in full.
- **An upgraded volume cannot go back:** Server 2019 does not recognize `refs-val-up34`, nor Server 2022 `refs-val-up37` (`ERROR_UNRECOGNIZED_VOLUME`), read-only or writable.

## Known gaps

- No outside program confirms a replay of the log.
- Only Windows gives the answers of REFS-CHK-CHECKSUM-006 (`linux-refs` opens no SHA-256 volume, the other two do not compare the digest) and REFS-GRD-NAME-010 (`linux-refs` leaves the name out without a word, OpenReFS fails the whole folder, `forefst` stopped for a reason of its own).
- Only Windows gives the whole answer of REFS-VAL-INFO-008 (`linux-refs` fails the file, `forefst` shows the last part of the permissions, OpenReFS shows none) and of REFS-VAL-STREAM-015 (`linux-refs` refuses the stream, the other two return wrong bytes). REFS-VAL-CHECKSUM-010 is confirmed by Windows; OpenReFS returns the same bytes only because it compares no digest.
- `linux-refs` does not open SHA-256 volumes. `forefst` gives an error for the files in packed containers, OpenReFS returns wrong bytes for them without an error. `readers.tsv` has each difference, and which of them a broken disk shares with its sound base.
- `forefst` has no answer for `refs-val-containers`: its guest has no room for that disk.
- Most cases of the area `LOG` have no careless reader of ours: it would have to replay the log. Where the mistake is to ignore the log, our reader, which never looks at it, is the careless one.
- `not-covered.md` lists the forms that are left out, with the reason.

## For the next phase

- A new disk starts from a job and a design; `.claude/skills/corpus-refs/SKILL.md` has the steps and the job language.

## Features

- `BOOT`: boot sector and its copy, 64 KiB clusters, 4096-byte sectors.
- `CHECKPOINT`: superblock lost, newest checkpoint torn.
- `LOG`: replay, records in several blocks and parts, old records and those of an older volume, a torn record, clones, snapshots, zeroed ranges and parts of rows that stand only in the log.
- `CONTAINER`: container table of several pages, one copy lost.
- `TREE`: three levels, inner keys, removed rows, an empty page, a wrong number of rows, one object table lost.
- `DIR`: rows that are no names, moved files beside folders, a lost page.
- `NAME`: case rules, UTF-16 oddities, label, a separator in a name.
- `DATA`: contents in the record, runs, holes, unwritten ranges, a lost run page.
- `STREAM`: named streams and snapshots, also of files with a second name.
- `COMPRESS`: LZ4, ZSTD, units, gaps, streams, packed data in two ranges, unknown format, a damaged unit.
- `INFO`: times, extended attributes, security, file identity.
- `LINK`: hard links, symbolic links, junctions, unknown tags, records in the table of another folder.
- `CHECKSUM`: SHA-256 volumes, digests in run rows, one wrong digest per kind, digests that are not enforced.
- `OLDV1`: ReFS 1.2.
- `OLDV3`: volumes of 3.1 and 3.4, and one that was upgraded.

## See also

- `rules.md`: what is in, who decides an answer, which broken forms are allowed.
- `not-covered.md`: the forms that are no case, with the reason.
