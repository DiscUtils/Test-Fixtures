# exFAT: cases and breaks no fixture holds

Every live case and rule is held in a fixture. This page lists what is not on any image besides, and what no wrong reader proves. A person reviews it (corpus-build, "Done means").

## Cases and rules

None is missing.

## Second values without an image

Another image shows the same mistake; [pruned.tsv](pruned.tsv) has a line for each, with the image that shows it.

- Dropped elements of a rule's break: BITMAP-002, BITMAP-004 (the up-case table's cluster), BOOT-004, BOOT-011, CHAIN-001, CHAIN-004, CHAIN-005, CHAIN-007, CHAIN-009, DIR-001, DIR-003, FILE-002,
  LABEL-001, LABEL-003, NAME-002, NAME-007, REGION-001, TIME-002, UPCASE-001, UPCASE-006 and UPCASE-009.
- EXFAT-BOOT-001: sectors of 1024 and 2048 bytes (4096 is held). EXFAT-STATE-003: ClearToZero alone. EXFAT-LABEL-006: a deleted GUID entry alone.

## Held, but not from the writer that the record names

- The FatFs routes of EXFAT-FILE-004, EXFAT-LABEL-004 and EXFAT-UPCASE-003: no FatFs program is built. The forms are edits, or made by the Linux driver.
- What only relan's exfat-fuse writes is an edit: the guest kernel has no FUSE.
- EXFAT-DIR-009: the folder of 256 MiB is made by an edit and not by 386318 files.
- EXFAT-FILE-003, EXFAT-BOOT-004 and EXFAT-DIR-007 depart from their records in how much data is written ([departures.tsv](departures.tsv)).

## Held, but no wrong reader proves it

[proof-kinds.tsv](proof-kinds.tsv) has each image, case, mistake and kind. Other than `other data` and `too strict`:

- `gate`: the right reader refuses or fails, and one without the test gives what the unbroken volume holds. Most rules of the boot sector.
- `silent`: EXFAT-INV-FILE-001 (b1), EXFAT-INV-SET-009: the wrong reader gives nothing or zeros.
- `does not end`: EXFAT-INV-CHAIN-003, EXFAT-INV-CHAIN-004, EXFAT-INV-DIR-002, EXFAT-INV-NAME-006.
- `not visible`: EXFAT-BOOT-009 (serial number), EXFAT-GUID-001, EXFAT-INV-GUID-001, EXFAT-INV-GUID-004: a listing has neither number. The tally has them.
- `no sibling`: EXFAT-BITMAP-001, EXFAT-BOOT-005, EXFAT-DIR-002, EXFAT-REGION-001, EXFAT-SET-001, EXFAT-TIME-004: the mistake fails on ordinary volumes as well.
- `judged`: EXFAT-TIME-005 and EXFAT-TIME-007 need a reader in another time zone than UTC; EXFAT-INV-BOOT-004 and EXFAT-INV-BOOT-005 give no volume either way; Linux itself refuses or fails the
  volume of EXFAT-BITMAP-005, EXFAT-BITMAP-007, EXFAT-INV-NAME-005 (b0) and both of EXFAT-INV-REGION-001.
