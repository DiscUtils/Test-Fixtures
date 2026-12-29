# partitions-mbr-inv-mbr-001-b0

**Facts** (generated from the build log and the tally): a 64 MiB image.

This does not hold here: no link of an EBR chain names the EBR it is in or an earlier EBR of the chain. What a careless reader does with it: element 0: returns LBA 49152 and 65536 again and again as 8, 9, 10 and on; element 1: never ends, reading LBA 47104 for ever.

Linux: the partitions of the loop again and again. Linux follows the loop until it has no more numbers. The right list was read from this disk by libblkid, sleuthkit.
