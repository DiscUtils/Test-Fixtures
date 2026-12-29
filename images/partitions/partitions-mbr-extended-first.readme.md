# partitions-mbr-extended-first

**Facts** (generated from the build log and the tally): a 64 MiB image.

An extended partition while fewer than three primary partitions exist, in slot 1 or in a slot before a used primary, or with empty primary slots: logical partitions are still numbered from 5. What a careless reader does with it: numbers logical partitions after the last used primary (returns 3 and 4 for 5 and 6 here). linux and libblkid agree on 5 and up; so do libfdisk, parted, gptfdisk, grub and Apple (traces/other-readers.md, numbering). EBRs at LBA 2048 and 16384; the link of EBR 1 is start 14336, size 14336. The words '(slot 1)' and '(slot 2)' are labels, not script text. Layout computed from traces/sfdisk.md, not run.

The right list was read from this disk by Linux and by libblkid, libfdisk, parted, grub, 7zip, sleuthkit, disktype.
