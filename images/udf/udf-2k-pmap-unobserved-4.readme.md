# udf-2k-pmap-unobserved-4

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1, type1 (the file set on the type1 one); a free space bitmap.

The files are in the second of two partitions. A reader that leaves out the partition's number finds nothing at the address.
