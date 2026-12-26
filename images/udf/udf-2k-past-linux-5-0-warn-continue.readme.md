# udf-2k-past-linux-5-0-warn-continue

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 1.50 (minimum read 1.50, minimum write 1.50, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

One of the lists of pieces was overwritten by its first entry, a fault of Linux up to 5.0. The rest of the file can still be read.
