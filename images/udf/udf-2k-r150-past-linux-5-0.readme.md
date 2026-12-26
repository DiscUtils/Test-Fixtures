# udf-2k-r150-past-linux-5-0

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 1.50 (minimum read 1.50, minimum write 1.50, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

The file grew within its last block under Linux 5.0, which did not write the new length into the list of pieces. The size counts, and the end reads as zeros.
