# partitions-mbr-type-unknown

**Facts** (generated from the build log and the tally): a 64 MiB image.

A primary partition with a type byte the reader has no name or file system for (e.g. 0xDA), beside a known one. What a careless reader does with it: lists only types it recognises: on this image partition 2 (type byte at 466 = 0xDA, no file system; util-linux names it "Non-FS data", util-linux:include/pt-mbr-partnames.h:87) is left out, or its type is replaced. MBR entry 2: 00 46 06 01 da c8 07 01 00 50 00 00 00 20 00 00.

The right list was read from this disk by Linux and by libblkid, libfdisk, parted, grub, 7zip, sleuthkit, disktype.
