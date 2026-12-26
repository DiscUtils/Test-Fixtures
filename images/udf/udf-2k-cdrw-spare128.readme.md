# udf-2k-cdrw-spare128

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps sparable; a free space bitmap.

A sparable partition with packets of 64 blocks and not the usual 32. One packet is moved and a file fills it, the old place holding another text. A reader with 32 built in does not find the second half of the packet in the sparing table and shows that text.
