# udf-val-name-013

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

The two names differ only in case, and each file has its own size and content. Linux keeps them apart, as UDF does. A reader that looks names up without their case opens one file for both.
