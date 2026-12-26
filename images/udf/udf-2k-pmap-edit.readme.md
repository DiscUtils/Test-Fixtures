# udf-2k-pmap-edit

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

Two descriptors have the same partition number, and the one with the higher sequence number counts. A reader that keeps the first one gets another partition.
