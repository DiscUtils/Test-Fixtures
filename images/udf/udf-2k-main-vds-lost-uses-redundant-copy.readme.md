# udf-2k-main-vds-lost-uses-redundant-copy

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

Every anchor names a main descriptor sequence that holds only zeros, while the reserve sequence is intact. A reader has to fall back to the reserve to open the volume at all.
