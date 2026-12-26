# udf-2k-freedbitmap-past-linux-2-6-12-ro

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a freed space bitmap.

Free space kept in the bitmap for freed blocks, and written by a Linux driver that still used it. Today's driver opens such a volume for reading only.
