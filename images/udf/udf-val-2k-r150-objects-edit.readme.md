# udf-val-2k-r150-objects-edit

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 1.50 (minimum read 1.50, minimum write 1.50, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

The 1.50 counterpart of the edited objects: File Entries of 176 bytes, most of them with an extended attribute space that no writer at hand makes. It exists because the place of the allocation descriptors depends on the length of that space, which a reader easily takes for zero. The extended attributes are also spread the ways the standard allows: some in a separate attribute file, one set behind a gap of zeros, and one header that names no place.
