# partitions-gpt-disk-grown

**Facts** (generated from the build log and the tally): a 128 MiB image.

A sound disk grown after partitioning: the backup header is where AlternateLBA says, below the last LBA, which holds no header; the primary is sound. What a careless reader does with it: requires AlternateLBA to be the last LBA, or a backup there: rejects the sound primary and returns no partitions. Linux reads the alternate at the primary's AlternateLBA and logs that it is not at the end of the disk (efi.c:480 compare_gpts).

The right list was read from this disk by Linux and by libblkid, libfdisk, gptfdisk, parted, grub, 7zip, sleuthkit, disktype.
