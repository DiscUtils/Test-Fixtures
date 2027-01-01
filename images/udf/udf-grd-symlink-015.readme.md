# udf-grd-symlink-015

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

The target of a symbolic link is kept in an extent, and the length of its only component says one byte more than the data has. The byte that a careless reader takes along is the first of the unused rest of the block. A target is seldom kept outside the file entry, so the check is easily made for the other form only.
