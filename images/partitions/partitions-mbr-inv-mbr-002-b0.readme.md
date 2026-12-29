# partitions-mbr-inv-mbr-002-b0

**Facts** (generated from the build log and the tally): a 64 MiB image.

This does not hold here: every link of an EBR chain names a sector inside the extended partition. What a careless reader does with it: crashes or hangs at the link, loses the partitions before it, or makes up a list (a number 8 with another start than LBA 129088 or another length than 1024 sectors).

Two lists are right for a reader that reads on, so number 8 is `optional` in the manifest: Linux, grub, sleuthkit and disktype list the partition that the link leads to as well, libblkid and libfdisk stop before it.
