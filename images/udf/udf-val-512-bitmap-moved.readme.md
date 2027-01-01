# udf-val-512-bitmap-moved

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 512-byte blocks; partition maps type1; a free space bitmap.

Block numbers and lists of descriptors that no writer here produces. The space bitmap, which mkudffs puts at block 0 of the partition, was moved away, and one file's extent lies at block 0: a reader that takes position 0 for no place shows zeros. Another file's descriptors go through 60 allocation extent descriptors, which Linux follows and a reader with NetBSD's limit of 50 does not. A folder of 84 long names, as the Linux driver itself writes it, has a list of descriptors that goes on in an allocation extent descriptor: a reader that walks the entry's list only shows 76 names.
