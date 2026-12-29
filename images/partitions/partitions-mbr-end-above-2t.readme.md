# partitions-mbr-end-above-2t

**Facts** (generated from the build log and the tally): a 2049 GiB image.

A partition whose start and size are each below 2^32 sectors but whose start plus size exceeds 2^32 (it ends above 2^32, disk over 2 TiB). What a careless reader does with it: adds start and size in 32 bits: the sum of partition 2 is 4294983680, which wraps to 16384, so the end lies before the start and the partition is cut, rejected, dropped or returned with a wrong length. linux-partitions, libfdisk and libblkid use 64 bits. freebsd computes the end in 32 bits and rejects it; edk2's 32-bit validity sum wraps and passes (traces/other-readers-2.md:105-120).

The right list was read from this disk by Linux and by libblkid, libfdisk, parted, grub, sleuthkit, disktype.
