# udf-2k-genisoimage-long-name-hangs

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 1.02 (minimum read 1.02, minimum write 1.02, maximum write 1.02) with 2048-byte blocks; partition maps type1; no free space map in the partition header.

A bridge volume whose writer let a name grow to 256 bytes, so that the byte for its length holds 0. The driver never comes to the end of that folder, while the ISO 9660 half of the disc is sound.
