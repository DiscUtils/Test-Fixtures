# partitions-mbr-logical-above-2t

**Facts** (generated from the build log and the tally): a 2050 GiB image.

A logical partition past 2 TiB: its start (extended start plus link plus relative start) exceeds 2^32 sectors, with the extended partition starting below 2^32 (its start field is 32 bits wide). What a careless reader does with it: adds the relative fields in 32 bits: partition 6 wraps to LBA 1050624 and returns other bytes, or EBR 2 wraps to LBA 1048576 and partition 6 is missing. linux and grub add in 64 bits; libblkid truncates the start to 32 bits and Apple wraps (traces/other-readers.md, long chain).

The right list was read from this disk by Linux and by libfdisk, grub, sleuthkit, disktype.
