# udf-val-extent-040

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

For UDF-VAL-EXTENT-040: the file /cases/UDF-VAL-EXTENT-040/f has three short_ad extents, the middle one of type 1 (allocated, not recorded) at its own block, which still holds the 2048 bytes written there. ECMA-167 says such an extent reads as zeros (ECMA-167_3rd.txt:3822) and Linux 7.3 reads zeros; a reader that reads the block returns the old bytes. 7-Zip 23.01 lists the file and refuses its content (Unsupported Method).
