# udf-2k-lvid-open

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

The counter for new file numbers stands at 0. Reading is not affected, but the next file that is written gets the number of the root directory if a writer does not take care.
