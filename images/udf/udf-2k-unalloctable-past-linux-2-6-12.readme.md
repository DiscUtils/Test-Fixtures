# udf-2k-unalloctable-past-linux-2-6-12

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space table.

Free space kept as a list of extents, after Linux 2.6.12 deleted a file. That driver writes the list back in the form of a file entry, so a reader that wants the tag of a space entry finds no list.
