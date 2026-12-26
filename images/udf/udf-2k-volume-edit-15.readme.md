# udf-2k-volume-edit-15

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

The volume's own descriptors, each changed in one way the writers here never write but a reader must take. Two volume names with different sequence numbers show which one a reader chooses, and the free space map is empty.
