# udf-512-mbr-past-mkudffs-2-2

**Facts** (generated from the build log and the tally): a 300 KiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 512-byte blocks; partition maps type1; a free space bitmap.

A small volume with a partition table, where mkudffs 2.2 put the descriptors right behind the first sector. They lie in the area that a reader usually skips.
