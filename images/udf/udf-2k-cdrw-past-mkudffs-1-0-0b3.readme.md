# udf-2k-cdrw-past-mkudffs-1-0-0b3

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps sparable; a free space bitmap.

The sparable volume of an early mkudffs: the stream for blocks that must not be used has a plain file entry, where the revision asks for an extended one.
