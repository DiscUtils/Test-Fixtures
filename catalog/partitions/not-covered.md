# Partition tables: cases and breaks no fixture holds

Every live case and rule is held in a fixture. This page lists what no other program confirms, what is not on any image besides, and what no wrong reader proves. A person reviews it
(corpus-build, "Done means").

## Cases and rules

None is missing.

## Partly confirmed, kept by the user

These two images stay as an exception (SI-142); every other image is confirmed by a working program, with the limits below.
[readers.tsv](readers.tsv) has what each program gave.

- PARTITIONS-APM-008 (`partitions-apm-packed-cd`): no program that was run gives the whole list. sleuthkit, disktype and file give the entries 1, 2, 3 and 5 as expected, and count the driver's entry in
  512-byte blocks; Linux and grub find that entry alone, at the expected place. Only Apple's own code (IOApplePartitionScheme.cpp, `dpmeOldSchool`) does both, and it was read, not run.
- PARTITIONS-INV-APM-001: libblkid, 7zip and sleuthkit refuse the map, which is the strict answer. No program lists the entry without a signature, which is the lenient one (user, SI-141); disktype gives
  the three sound entries under their numbers and leaves the bad one out.

## Confirmed, but not by Linux

- Linux departs, and others give the answer: every other row of [linux-differs.tsv](linux-differs.tsv) but the names that libblkid trims.
- PARTITIONS-INV-APM-003: the lenient answer comes from `file` alone, without the bytes. The other programs refuse the map or stop early.

## Confirmed, but not in every field

- PARTITIONS-INV-GPT-004, PARTITIONS-INV-GPT-005, PARTITIONS-INV-GPT-006: others give the list, and Linux alone the bytes.
- Partitions above 1 GiB: the first and the last MiB were compared. The listing has no content for those above 4 GiB (PARTITIONS-MBR-044, PARTITIONS-APM-010).
- The status word of an Apple map (PARTITIONS-APM-014, PARTITIONS-APM-015): `file` alone shows it, of the first entries.
- PARTITIONS-INV-GPT-001: no program that lists this GPT shows the types and the attributes.

## Held, but not from the writer that the record names

Forms of `fixparts`, FreeBSD's `gpart`, Windows and Disk Utility are field edits: none of these was run.

## Held, but no wrong reader proves it

The wrong reader does not end or crashes (`does not end` in [proof-kinds.tsv](proof-kinds.tsv)), so a test sees it only by its time limit: PARTITIONS-INV-APM-003, PARTITIONS-INV-APM-004,
PARTITIONS-INV-GPT-002, PARTITIONS-INV-MBR-001, PARTITIONS-INV-MBR-009.
