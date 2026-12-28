# FAT: forms left out

Forms the audit confirmed as real but absent from the catalog, left out on purpose. The corpus tests a reader, it is not an
encyclopedia: a form gets a record if a real writer makes it or a sensible reader could handle it wrongly, and forms that test the
same reader mistake share one record. Each line gives the form, then the reason and the records that stand for it.

## A record already tests the same reader mistake

- **FAT32 volume with no data cluster at all.** A reader meets it as a root cluster outside the volume, FAT-INV-BPB-012; no data
  cluster on FAT12 is FAT-INV-BPB-006.
- **FAT32 layout with BPB_FATSz16 also set, on fewer than 65525 clusters.** FAT-INV-BPB-010 sets both FAT size fields on a larger
  volume. No writer makes it.
- **BPB_FSInfo 0 with no FSInfo sector at sector 1.** FAT-INV-FSINFO-002 has a sector that is
  not an FSInfo sector, and a reader that insists on one is seen there. No writer makes the two together.
- **FAT32 with a BPB_RootEntCnt that is not a multiple of the entries per sector.** FAT-BPB-043 has a non-zero count on FAT32 and
  FAT-INV-BPB-005 the uneven count. No writer makes it.
- **FAT32 with root cluster 0 and a non-zero BPB_RootEntCnt.** FAT-INV-BPB-012 has root cluster 0 and FAT-BPB-043 the count. No
  writer makes it.
- **A label's long-name slot that no longer matches the label** (`mlabel`, then `fatlabel`). FAT-LABEL-025 has a label behind
  long-name slots, and the orphan-slot records have slots that match no entry.
- **A second '.' or '..' in a later slot of a subdirectory.** FAT-INV-DIR-001 has dot names where they do not belong, and
  FAT-INV-DIR-002 has them in later slots.
- **The lower-case bit 0x20 of byte 12 on an entry whose short name is itself illegal.** FAT-SFN-032 has the bit, FAT-INV-SFN-001 and
  FAT-INV-SFN-002 the illegal bytes. The two together change only what `fsck.fat` accepts.
- **FreeDOS SYS writing its backup boot sector over a sector of the first FAT copy.** A reader meets copies that differ,
  FAT-TABLE-029. FAT-INV-BPB-015 has the backup sector number outside the reserved area.
- **A directory rename cut after the new entry is written with first cluster 0.** The new entry has the bytes of FAT-INV-DIR-006.

## A reader does not see the difference

- **FreeDOS format's own boot code.** A reader does not interpret boot code; FAT-BOOT-009 has two other writers' code.
- **Two lost chains that merge, or a lost chain that runs into its own cycle.** A reader does not reach lost chains
  (FAT-INV-CHAIN-005).
- **A lost chain whose last link enters a file's cluster.** As above (FAT-INV-CHAIN-005).
- **A lost chain of 4 GiB.** As above; only the size `fsck.fat` gives the recovered file is affected.
- **A lost chain on a FAT12/16 volume whose root is full.** Only `fsck.fat`'s repair fails; FAT-ROOT-005 has the full root.
- **A FAT32 root chain that reaches a free cluster after its first.** The repair differs from that of FAT-INV-ROOT-001, but linux
  refuses both; FAT-INV-CHAIN-008 has a file's chain that does the same.
- **A chain longer than 4 GiB.** Only a 32-bit wrap in `fsck.fat` differs from FAT-FILE-029.
- **A FAT of 4 GiB.** Only a 32-bit wrap in `fsck.fat`; linux mounts it. No writer makes it.
- **A directory with several subdirectories and too low a link count.** It opens and lists; only a later `rmdir` finds the error.
  FAT-INV-DIR-009 has the attribute break behind it.

## Tested by one mount option of linux only

- **DOS 1.x floppy without a BPB whose jump bytes are neither `EB xx 90` nor `E9`.** Only linux with `dos1xfloppy` looks at the jump.
  FAT-INV-BPB-016 has the other conditions of that path. No writer makes it.
