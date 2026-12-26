# udf-2k-vds-unobserved

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

The partition's descriptor says that it goes on behind the end of the disk. All files lie before that, and the driver opens the volume.
