# udf-2k-lvid-warn-continue

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

The integrity sequence ends in a descriptor with version 0, as wrudf writes it. A reader that is strict about the version may lose the good descriptor in front of it.
