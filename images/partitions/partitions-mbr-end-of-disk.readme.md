# partitions-mbr-end-of-disk

**Facts** (generated from the build log and the tally): a 64 MiB image.

A primary partition that ends exactly on the last sector of the disk (start_sect + nr_sects equals the disk's sector count), beside an earlier partition of a different size and type. What a careless reader does with it: checks the end of a partition off by one (takes start + size as the last sector, or rejects start + size >= disk sectors) and on this image returns partition 2 with 32767 sectors (its last sector, 0x22 fill, lost), reports it as past the disk end, or leaves it out; partition 1 is returned right.

The right list was read from this disk by Linux and by libblkid, libfdisk, parted, grub, 7zip, sleuthkit, disktype.
