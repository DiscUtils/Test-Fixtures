# partitions-gpt-slots-unordered

**Facts** (generated from the build log and the tally): a 64 MiB image.

Entries whose table order is not their order on disk (entry 1 starts after entry 2, e.g. a partition created by sgdisk or sfdisk in an earlier hole). What a careless reader does with it: sorts by StartingLBA and numbers in that order (returns 1 = 2048/16384, 2 = 40960/8192), or takes a length up to the next start (38912 sectors for the partition at 2048 instead of 16384, and up to the usable or disk end for the one at 40960). linux sorts nothing and takes each length from the entry's own LBAs; traces/other-readers-2.md: all programs read keep table order.

The right list was read from this disk by Linux and by libblkid, libfdisk, gptfdisk, parted, grub, 7zip, sleuthkit, disktype.
