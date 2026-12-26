# udf-2k-reserve-vds-lost

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

The reserve descriptor sequence is gone, and only the main one is left. Every reader opens such a volume; it loses only its safety copy.
