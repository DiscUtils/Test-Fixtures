# udf-val-2k-objects-edit-open

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

Objects at the edge of what the standard allows and that the driver still opens: full entries, empty continuations, extents of the largest length, character sets that are not CS0. Most readers decide these cases by accident.
