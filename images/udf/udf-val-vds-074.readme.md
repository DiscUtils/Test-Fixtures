# udf-val-vds-074

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

UDF-VAL-VDS-074: the file set descriptor sits at partition block 200, both logical volume descriptors name it, and its old place is zeroed. A reader that looks for the file set at the partition's first blocks finds none.
