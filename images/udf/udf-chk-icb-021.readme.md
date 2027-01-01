# udf-chk-icb-021

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

For UDF-CHK-ICB-021: the extended file entry of /cases/UDF-INV-AD-002/f has the reserved allocation type 4 with valid checksums. Linux 7.3 fails the entry with EIO; 7-Zip 23.01 reads the type as short_ad and returns the file's 512 bytes; udfinfo 2.3 says nothing.
