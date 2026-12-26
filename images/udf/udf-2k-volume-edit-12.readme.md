# udf-2k-volume-edit-12

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

The volume's own descriptors, each changed in one way the writers here never write but a reader must take. The tag fields and the type bits of the bitmap's address differ from the usual, and the counter of unique IDs is behind the files.
