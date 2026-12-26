# udf-2k-3g-past-mkudffs-1-0-0b1

**Facts** (generated from the build log and the tally): a 2560 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space table.

The same overflow on a larger disk, where the type bits now claim that the table goes on elsewhere. A reader that follows them ends up at a block that holds no descriptors.
