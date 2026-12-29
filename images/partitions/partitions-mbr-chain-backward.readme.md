# partitions-mbr-chain-backward

**Facts** (generated from the build log and the tally): a 64 MiB image.

A chain whose order differs from disk order: a link points to an EBR at a lower LBA than the current one (a logical partition created later in free space before existing ones). What a careless reader does with it: requires each link to point forward and cuts the list, or numbers logical partitions by disk position: partition 7 missing, or 6 and 7 swapped. Worked: EBR 1 LBA 32768 link start 51200 size 22528; EBR 2 LBA 83968 link start 14336 size 14336 (LBA 47104); EBR 3 link zero. A forward-only reader returns 5 and 6; a position-numbering reader calls LBA 49152 number 6.

The right list was read from this disk by Linux and by libfdisk, parted, grub, sleuthkit, disktype.
