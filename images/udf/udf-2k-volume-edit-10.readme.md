# udf-2k-volume-edit-10

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

The volume's own descriptors, each changed in one way the writers here never write but a reader must take. The sequence ends at an empty block instead of a terminating descriptor, and several integrity descriptors follow one another.
