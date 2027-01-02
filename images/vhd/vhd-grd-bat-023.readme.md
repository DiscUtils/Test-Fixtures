# vhd-grd-bat-023

**Facts:** files `disk.vhd` (image, 4197888 bytes). It is a disk of 8 MiB with 512-byte sectors: the content of the disk at 0+3145728; an error for every sector of 6291456+2097152; zeros elsewhere.

**Two answers are right:** the disk is refused with an error, or it reads exactly as the listing.

VHD-GRD-BAT-023: An entry is 0xFFFFFFFE, the largest that is not unused, so that entry plus sectors per block does not fit in 32 bits. A reader whose bounds test adds the block length to the entry in 32 bits accepts it, reads far outside the file and shows the empty answer as zeros.

Read by Windows Server 2025, with an error, as expected.
