# Rules for `partitions` records

**Version:** 4, 2026-12-30 (user, SI-139, SI-141 and SI-142): frozen for every area. **Record format:** version 6. **Changes:** version 1 answers the draft's open lines;
version 2 adds the two rows on one bad entry and on a link out of the extended partition (section 7); version 3 adds five rows of faults there, and the optional partition;
version 4 moves the file to record format 6 and the names of SI-144, with no change to a ruling.

The record, its vocabulary, placement and the general rulings are in `.claude/skills/_shared/record-format.md`, at the version
above. This file holds only what is specific to `partitions`. A rule marked (user, date) is a user decision and is not reopened by a
worker, reviewer or settler. One user decision covers all lines marked (SI-139).

## 0. Run facts

- Sources (`catalog/partitions/sources.json`), under `${CORPUS_SRC:-$HOME/.cache/corpus-src}/<name>/<version>`. What defines each table:
  - GPT and the protective MBR: `uefi-spec` 2.11, chapter 5 (lines 12300 to 12875 of its text). `efi-spec` 1.10, chapter 11.2 (lines 16750 to 17200), only for what older
    disks may hold. `edk2` is the UEFI project's code, one program among the others; `ms-disks` where all are silent.
  - MBR: `ms-disks` (partition table fields, extended boot records) and `uefi-spec` 5.2.1 (a valid legacy MBR). No standard exists: what neither says is
    convention, and needs two programs of independent origin that agree.
  - APM: `inside-macintosh-devices` (chapter 3), then Apple's own code: `IOStorageFamily`, `pdisk`.
- Independent programs (no common code): `linux`, `util-linux` (libfdisk and libblkid count as one), `parted`, `gptfdisk`, `grub`, `freebsd-src`, `edk2`, Apple's.
- Cut-off: linux `v2.6.12`, the oldest tag of the reference reader's history (SI-139).
- Areas (the `area` field) and what they own. One case feature per table: `PARTITIONS-MBR`, `PARTITIONS-GPT`, `PARTITIONS-APM`, `PARTITIONS-MIXED` (user, 2026-12-29).
  - `mbr-table` (MBR): the sector at LBA 0: signature, disk ID, the four entries, types, boot flag, CHS fields, sizes and limits.
  - `mbr-logical` (MBR): the extended partition, the chain of extended boot records (EBR), logical partitions and their numbers.
  - `gpt-header` (GPT): the protective MBR, the header at LBA 1, the backup header and backup entry array, CRCs, where the arrays lie, disk GUID.
  - `gpt-entries` (GPT): the entries: type, ID, first and last LBA, attributes, name, unused entries, order, overlap, entry size and count.
  - `apm` (APM): the driver descriptor record, the map entries, block size, names, types, status bits.
  - `mixed` (MIXED): hybrid MBR, an old table left behind, APM beside MBR or GPT.
  - Cross-area: a hybrid MBR is `mixed`; a protective MBR that holds only its 0xEE entry is `gpt-header`; a second extended partition is `mbr-logical`.
- Audit wave limit: 2 whole-catalog waves, no targeted waves (the target is small).

## 1. Scope

The default scope is conventions section 7, and the goal and its limit are at the top of the conventions.

What is valid (record-format section 8): the defining source of each table (section 0) decides, where it speaks. For MBR, where it is silent, a form is in only when two
unrelated programs agree on it (SI-139). Exceptions, all (SI-139):

- Harmless departures in a protective MBR that programs write or leave (a size that does not fit the disk, a boot flag) are valid, with one right answer.
- Chain forms that old systems wrote and `ms-disks` forbids (link before data in an EBR, a data partition in entry 3) are rules, not cases: strict gives an error, lenient reads them.
- A form that the defining source forbids and no program writes is no record.

Format-specific exceptions:

- In: MBR with primary, extended and logical partitions; GPT with header, entry array, backup and protective MBR; the Apple partition map; disks with more than
  one table; 512-byte and 4096-byte sectors where the table depends on it; damaged forms (user, 2026-12-29).
- Out: Windows dynamic disks, BSD disklabels, Sun labels, boot code, and the file systems inside the partitions (user, 2026-12-29). So also: whether a partition holds
  a file system, whether LBA 0 is a FAT boot sector, partitions nested in a primary partition of another type (Minix, Solaris, Unixware), MBR forms of DOS
  replacements (Ontrack, EZ-Drive), AIX volumes.
- Test components, not combinations (user, SI-124). A form is a stub only when it names the mistake a plausible reader makes and what it then visibly returns (SI-131).
- A reader is told which kind of table to read, except where a table's own definition speaks of the other one (SI-136, SI-139).

## 2. Writers

Record-format section 9. The entries are `writers` in `catalog/partitions/sources.json`.

- Reference writers: `sfdisk` (and `fdisk`, the same library), `sgdisk` (and `gdisk`, `fixparts`), `parted`; for APM Apple's `pdisk` and `parted`.
- Common writers: Windows, Disk Utility (closed; forms known from their documents, built by field edits); `edk2` and FreeBSD's `gpart` (forms
  known from their code, not run).
- Reference reader: `linux-partitions` (`block/partitions/`: msdos.c, efi.c, mac.c).
- Debugging tools (never writers): `partx`, `blkid`, `dd`, hex editors.

## 3. Checker and verdict mapping

- Checker: none. `sgdisk --verify`, `sfdisk --verify` and `parted check` report and do not repair by themselves; `expected.checker` is left out (SI-139).
- The log: none.
- The reader's open step and read: attach the image as a disk with the fixture's sector size and let the kernel scan it; then per partition number, start, size,
  `PARTUUID`, `PARTNAME`, `PARTTYPE` where given, and the bytes of the partition. `refuses` = the kernel finds no table of that kind; `error-on-access` = a partition is
  left out or cannot be read.
- Known disagreements: `traces/linux-partitions.md`.

## 4. Key mapping and build host

- Option keys: `<tool>:<option>` for `sfdisk`, `sgdisk`, `parted`, `pdisk`; `sfdisk:<header>` for the header lines of its script (`label`, `label-id`, `first-lba`,
  `last-lba`, `table-length`, `sector-size`, `grain`); rows of `catalog/partitions/keys.tsv`.
- Standard build host: WSL Ubuntu 24.04; util-linux 2.42.4, gptfdisk 1.0.10, parted 3.8 and pdisk-10 built from source; the corpus build VM (QEMU, linux v7.3) as reader.
- Closed-writer base dumps: none.

## 5. Reference kinds

The closed list of references a field edit may use. `S` is the sector size; an LBA is a byte offset `LBA * S`:

- `the MBR` (LBA 0); `entry N of the MBR` (N from 1, byte 446 + 16 * (N - 1))
- `the K-th EBR` (K from 1: the first lies at the extended partition's start, each next one where entry 2 of the one before points); `entry N of the K-th EBR`
- `the primary GPT header` (LBA 1); `the backup GPT header` (the LBA in AlternateLBA of the primary one; in a sound disk the last)
- `entry N of the primary GPT array`, `entry N of the backup GPT array` (N from 1; PartitionEntryLBA of that header * S + SizeOfPartitionEntry * (N - 1))
- `the driver descriptor record` (byte 0); `entry N of the partition map` (N from 1; byte N * the map's block size)
- `LBA n` and `the last LBA` for a disk's length or stray bytes

Locators: `catalog/partitions/locators.tsv`. Edit values: MBR and GPT integers little-endian (`u8`, `u16le`, `u32le`, `u64le`), APM integers big-endian (`u16be`, `u32be`);
GUIDs as text, stored in the mixed-endian GPT order; names as quoted text; byte strings as hex; fills as `<byte> x <count>`.

- Derived values an edit can leave stale (each edit says `recompute`, `leave-stale` or `none` as `checksum`): the entry array's CRC in both headers, each header's own CRC
  (computed with its field zero), the backup copies. MBR and APM have no checksum.
- Compressed structures: none.

## 6. Objects and granularity

- Objects (with the structs each owns): `mbr` (sector, disk ID, entry), `ebr chain`, `protective mbr`, `gpt header` (primary and backup), `gpt entry array` (entry,
  attributes), `gpt name`, `apm driver record`, `apm map` (entry), `disk with several tables` (no struct).
- Granularity: one case per on-disk form that changes what a reader returns and for which a mistake can be named. A plain value (a type byte, a GUID, a name) has one
  representative and its edges. Sector size is a setting (`variants` 512 and 4096), a case of its own only where the table's position or a unit changes.
  One case for one mistake in one code path, whatever field shows it.

## 7. Format-specific rulings

All (SI-139) unless marked.

- **The answer of a fixture** is the list of partitions. Of the disk: the kind of table, its ID (MBR disk signature, GPT disk GUID), the sector size used. Of each partition: number,
  first byte, length, content hash, and type, ID, name, attributes or boot flag where the table itself has them. An MBR partition has no ID and no name; an ID that a
  program makes from the disk signature is not compared.
- **Numbers:** MBR primary = its slot, 1 to 4 (empty slots leave gaps); logical = 5 and up in chain order; GPT and APM = the entry's place in the table, from 1.
- **Extended partitions** are a container and not in the list; a reader's extra line for one is not compared. The map's entry for itself (`Apple_partition_map`) and free-space
  entries (`Apple_Free`) are entries like others in APM: listed, with their number and type.
- **Which table** (SI-136). The reader is told it. Another table on the disk counts only where the definition of the named one mentions it:
  - GPT named, no protective MBR: strict finds no GPT, lenient lists the GPT.
  - Hybrid MBR, GPT named: the GPT's partitions. MBR named: the MBR's real entries; the 0xEE entry is not compared.
  - An old table left behind: a record only if reading the named table goes wrong because of it.
- **A sound second copy** answers: with a damaged primary GPT and a sound backup, the partitions of the backup are the one right answer. With a sound primary, its partitions
  are, whatever the backup holds. Linux reads a backup only with the kernel parameter `gpt`; `expected.reader` says what it does without.
- **Faults without a second copy** have a strict and a lenient answer; a strict reader may always refuse the whole table:

  | Fault | Strict | Lenient |
  |---|---|---|
  | partitions overlap | an error for those that overlap | every one as written |
  | a partition runs past the disk's end | an error for it | as written; bytes past the end are not compared |
  | the EBR chain is broken or loops | an error | the partitions before the break, each once |
  | an EBR form `ms-disks` forbids (section 1) | an error | read by the entries' types, in slot order |
  | one bad entry in an otherwise sound table (end before start, a map entry without its signature) (user, SI-141) | an error | the entry as written, of which only the start is compared; the sound ones right |
  | a chain link names a sector outside the extended partition (user, SI-141) | an error | the partitions before the link, alone or with what the link leads to: that one is `optional` in the manifest (user, SI-142) |
  | a logical partition starts at its own boot record (user, SI-142) | an error for it | as written |
  | the extended partition runs past the disk's end, and its logical partitions do not (user, SI-142) | an error | the logical partitions |
  | the entries of a map give different counts (user, SI-142) | an error | as many as the first entry says |
  | the count of a map is larger than the map (user, SI-142) | an error | the entries that have the signature |
  | the block size of a map is not usable (user, SI-142) | an error | the entries, with blocks of 512 bytes |

  Only the partition behind such a link is optional; every other one has to be listed. Silent cutting, dropping, repeating or hanging is wrong. A rule whose only nameable mistake is one of the two allowed answers is no record.
- **Images that show the mistake:** at least two partitions of different size and type, each filled with its own content, and free space that holds other bytes. One damage per image,
  one image per rule; a second only for a really different failure. One record per mistake: of two records that catch the same one, one stays (orchestrator, from the brief).

## 8. Scoped view keys

Written by `make-designs.py registry` from `REGISTRY` in the plug-in's phase2.py; do not edit by hand. The table's other values are the tally's facts
(`facts.md`).

| Key | Meaning | Kind | Encoding | Source |
|---|---|---|---|---|
| `partitions:table` | Disk: the kind of table that libblkid finds (PTTYPE): mbr, gpt or apm | named | mbr, gpt or apm | reader |
| `partitions:start` | Partition: the first byte, from the kernel's /sys/block/<disk>/<partition>/start | number | bytes from the start of the disk | reader |
| `partitions:type` | Partition: the type, from libblkid | text | MBR: 0x and the byte; GPT: the GUID in small letters; Apple: the text | reader |
| `partitions:id` | Partition: the GPT's own GUID, from the kernel's PARTUUID; null for the other tables, which store none | text | GUID in small letters | reader |
| `partitions:name` | Partition: the name, from libblkid; null in an MBR, which has none | text | text | reader |
| `partitions:kernel_name` | Partition: the kernel's PARTNAME, only where it is not `partitions:name`: the kernel cuts a GPT name to 8 bits a character (block/partitions/efi.c) | text | text | reader |
| `partitions:flags` | Partition: the MBR's boot byte or the GPT's attributes, from libblkid; null for an Apple map, whose status word it does not read | text | 0x and hex digits | reader |
