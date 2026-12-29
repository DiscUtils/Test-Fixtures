# partitions-apm-data-area

**Facts** (generated from the build log and the tally): a 64 MiB image.

A data area that does not cover the partition: pmLgDataStart above 0 and/or pmDataCnt smaller than pmPartBlkCnt or zero (A/UX, free entries). What a careless reader does with it: takes the data area as the partition: returns entry 2 as first LBA 2112, length 14336, and entry 3 with length 0 (or drops it).

The right list was read from this disk by Linux and by libblkid, grub, 7zip, sleuthkit, disktype, file.
