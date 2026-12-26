# udf-2k-ext-ad

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

One file's extents are recorded with extended allocation descriptors of 20 bytes, and they are complete and right: three pieces of 5000 bytes. ECMA-167 has this form; UDF forbids writing it, but the bytes have one meaning, so a right reader reads the file. It may not take the descriptors for the short or the long kind, which gives other data. `udf-2k-objects-edit-refused` has the wrong flag instead: the type says extended, and the descriptor is a short one.
