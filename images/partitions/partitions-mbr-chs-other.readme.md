# partitions-mbr-chs-other

**Facts** (generated from the build log and the tally): a 64 MiB image.

CHS fields that do not encode the LBA fields (saturated FE FF FF past cylinder 1023, all zeros, or stale values), LBA fields right. What a careless reader does with it: derives start or end from the CHS fields or rejects the entry when they disagree with the LBA fields: on this image (255 heads, 63 sectors) entry 1's zeros name no sector (sector number 0), entry 2's FE FF FF is LBA 16450559, past the 131072-sector disk, and entry 3 reads as LBA 4096, 4096 sectors instead of 32768 and 32768.

The right list was read from this disk by Linux and by libblkid, libfdisk, parted, grub, sleuthkit, disktype.
