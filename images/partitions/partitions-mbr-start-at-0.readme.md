# partitions-mbr-start-at-0

**Facts** (generated from the build log and the tally): a 64 MiB image.

A primary partition starting at LBA 0 (covers the MBR itself, as isohybrid ISO images have it), beside an ordinary one. What a careless reader does with it: takes start 0 as an unused or invalid entry: partition 1 is missing and only partition 2 is listed. Neither ms-disks nor uefi-spec 5.2.1 says anything about start 0 (uefi forbids overlap of partitions with each other, not with the MBR). Listed by linux-partitions, libfdisk, libblkid, gptfdisk, grub and edk2; skipped by freebsd and Apple, and by parted after a question (traces/other-readers-2.md:105-120).

The right list was read from this disk by Linux and by libblkid, libfdisk, grub, sleuthkit.
