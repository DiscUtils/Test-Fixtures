# partitions-val-gpt-006

**Facts** (generated from the build log and the tally): a 64 MiB image.

The primary entry array not at LBA 2: PartitionEntryLBA points further in (moved array, sgdisk --move-main-table), other bytes at LBA 2. What a careless reader does with it: reads the entries at LBA 2 whatever PartitionEntryLBA says. Without a check of the array CRC it returns partition 2 at LBA 40960; with the check and no use of the backup it returns no partitions. One that checks the CRC and then falls back to the backup is right here all the same; PARTITIONS-DMG-GPT-033, PARTITIONS-DMG-GPT-034 catches it when it computes the place of the backup array too.

The right list was read from this disk by Linux and by libblkid, libfdisk, gptfdisk, parted, grub, 7zip, sleuthkit, disktype.
