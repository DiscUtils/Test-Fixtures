# udf-2k-lvid-unobserved

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

The counter for new file numbers is at the end of 32 bits. Reading is not affected; a writer has to step over 0 after the next file.
