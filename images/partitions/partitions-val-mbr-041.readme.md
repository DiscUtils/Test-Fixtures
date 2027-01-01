# partitions-val-mbr-041

**Facts** (generated from the build log and the tally): a 64 MiB image.

The first EBR uses entry 3 for a second partition (LBA 45056, 1024 sectors) beside the partition in entry 1 and the link in entry 2 (the OS/2 form). What a careless reader does with it: reads only entries 1 and 2 of each EBR: the partition at LBA 45056 is missing and the two behind it are numbered 6 and 7 instead of 7 and 8.

The right list was read from this disk by Linux, libblkid, grub, sleuthkit, disktype. libfdisk, 7zip list something else. parted finds no table.
