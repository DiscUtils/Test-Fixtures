# udf-2k-1536m-past-mkudffs-1-0-0b1

**Facts** (generated from the build log and the tally): a 1536 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space table.

A disk so large that an early mkudffs wrote a wrong length into its table of free space: the count overflowed into the bits for the extent type. Readers of old volumes meet it on disks of 1 to 2 GiB, and only a reader that counts free space notices.
