# udf-2k-genisoimage

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 1.02 (minimum read 1.02, minimum write 1.02, maximum write 1.02) with 2048-byte blocks; partition maps type1; no free space map in the partition header.

A bridge disc as common burning software made it: the same files seen through ISO 9660 and through UDF. Its UDF side has no map of free space and a read-only partition, and its file entries lie in an order no other writer here uses.
