# udf-2k-pd-access-read-only-only

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

A volume whose partition says that it can be written once, on media that is not. The driver opens it for reading only; its files are ordinary.
