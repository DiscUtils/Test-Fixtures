# udf-dmg-space-049

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

The one block of the space bitmap is zero, as a lost sector leaves it. Nothing that only reads files needs the bitmap, so everything is there. A reader that loads it when it opens the volume must not fail over it.
