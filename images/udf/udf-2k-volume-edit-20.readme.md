# udf-2k-volume-edit-20

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1, type1 (the file set on the type1 one); a free space bitmap.

The volume's own descriptors, each changed in one way the writers here never write but a reader must take. There are two partitions, each with its own map of free blocks. The driver shows the free space of the one with the files.
