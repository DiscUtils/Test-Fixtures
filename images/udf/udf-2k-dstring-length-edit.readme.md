# udf-2k-dstring-length-edit

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

The length byte of the volume's name is larger than the field. A reader that trusts it reads past the end of the field, so this is a test of care as much as of the format.
