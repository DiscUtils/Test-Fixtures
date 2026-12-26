# udf-2k-cdr-closed-fsd-open

**Facts** (generated from the build log and the tally): a 1028 KiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1, virtual (the file set on the virtual one); no free space map in the partition header.

The volume's start address names the second partition, the virtual one. A reader that takes every address for one in the first partition ends up at another root directory.
