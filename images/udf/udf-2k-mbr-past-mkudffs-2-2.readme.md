# udf-2k-mbr-past-mkudffs-2-2

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

A partition table in the first sector, over the whole volume, as mkudffs 2.2 wrote it with a starting address that is not valid. A reader must not take the disk for a partitioned one that starts elsewhere.
