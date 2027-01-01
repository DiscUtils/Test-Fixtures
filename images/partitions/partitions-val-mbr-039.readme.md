# partitions-val-mbr-039

**Facts** (generated from the build log and the tally): an image.

An isohybrid ISO image as xorriso 1.5.8.pl02 writes it with -iso_mbr_part_type 0x17: entry 1 covers the whole image from LBA 0 and holds the EFI entry. The writer makes the overlap on purpose and Linux, libblkid, libfdisk, grub and sleuthkit read both entries, so both as written are the answer.
