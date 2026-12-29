# partitions-apm-block-count-small

**Facts** (generated from the build log and the tally): a 64 MiB image.

Driver descriptor block count (sbBlkCount) smaller than the disk and than a partition's end, or zero (image enlarged or written to a larger disk, or a record made without it). What a careless reader does with it: bounds the partitions or the disk by sbBlkCount: with 8192 cuts data1 to 8128 sectors and drops data2 and the free entry, or rejects the table; with 0 finds no partitions.

The right list was read from this disk by Linux and by libblkid, grub, 7zip, sleuthkit, disktype, file.
