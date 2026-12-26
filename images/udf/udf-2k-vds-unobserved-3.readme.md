# udf-2k-vds-unobserved-3

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

There is a further partition descriptor that no map uses. A reader should match descriptors by number and not take the last one.
