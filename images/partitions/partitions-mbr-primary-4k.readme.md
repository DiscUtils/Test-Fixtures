# partitions-mbr-primary-4k

**Facts** (generated from the build log and the tally): a 64 MiB image.

An MBR disk with 4096-byte logical sectors: start and size count 4096-byte sectors, the table stays in the first 512 bytes. What a careless reader does with it: multiplies LBAs by 512, or looks for 55 AA at the end of the sector: partition 1 comes out at byte 131072 with 1048576 bytes of filler (8 times too small), or no table is found. 55 AA is at bytes 510-511; bytes 4094-4095 of LBA 0 are zero (sfdisk zeroes the sector buffer).

The right list was read from this disk by Linux and by libblkid, libfdisk, parted, sleuthkit.
