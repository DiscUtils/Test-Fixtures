# partitions-mbr-chain-4k

**Facts** (generated from the build log and the tally): a 64 MiB image.

4096-byte sectors: EBR position, data start and link start are counted in logical sectors. What a careless reader does with it: multiplies by 512 in the chain walk: reads byte 2097152 (inside partition 1) for the first EBR, so the logicals are missing. EBRs at LBA 4096, 5888, 7936; links start 1792 size 1792, start 3840 size 2816. linux, grub, libblkid and Apple scale by the sector size; edk2 reads the chain at link * 512 (traces/other-readers.md). Layout from traces/sfdisk.md:148-176, computed, not run.

The right list was read from this disk by Linux and by libblkid, libfdisk, parted, sleuthkit.
