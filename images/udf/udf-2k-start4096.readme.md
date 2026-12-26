# udf-2k-start4096

**Facts** (generated from the build log and the tally): a 16 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks, beginning at block 4096; partition maps type1; a free space bitmap.

The volume starts 8 MiB into the disk. The driver does not look for the recognition descriptors so far behind, and opens it by the anchor alone.
