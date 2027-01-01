# udf-val-vds-075

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

UDF-VAL-VDS-075: neither volume descriptor sequence has a terminating descriptor; each ends at a zero block. A reader that insists on one shows no volume.
