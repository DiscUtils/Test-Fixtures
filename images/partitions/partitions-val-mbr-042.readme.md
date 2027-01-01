# partitions-val-mbr-042

**Facts** (generated from the build log and the tally): a 64 MiB image.

The first EBR has two links: entry 2 names the second EBR and entry 3 the third. What a careless reader does with it: follows both links and lists LBA 65536 twice, or follows the last one and loses LBA 49152.

The right list was read from this disk by Linux, libblkid, libfdisk, grub, sleuthkit. 7zip, disktype list something else. parted finds no table.
