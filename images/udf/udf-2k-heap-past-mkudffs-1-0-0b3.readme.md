# udf-2k-heap-past-mkudffs-1-0-0b3

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

An early mkudffs left whatever was in memory in the unused part of its anchors. The bytes mean nothing, and a reader that wants zeros there finds no volume.
