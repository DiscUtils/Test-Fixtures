# udf-2k-fid-crc-short-hangs

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.00 (minimum read 2.00, minimum write 2.00, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

A folder of many entries, one of which says that its checksum covers less than it does. The driver stays at that entry and gives the same name for ever; the rest of the folder is sound.
