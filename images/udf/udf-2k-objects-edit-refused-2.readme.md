# udf-2k-objects-edit-refused-2

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

A symbolic link whose path is longer than one block. The driver refuses it, although the volume holds the whole path; a reader without that limit gives the full target.
