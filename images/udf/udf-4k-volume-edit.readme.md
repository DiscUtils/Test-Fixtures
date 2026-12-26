# udf-4k-volume-edit

**Facts** (generated from the build log and the tally): a 16 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 4096-byte blocks; partition maps type1; a free space bitmap.

A volume with blocks of 4096 bytes whose recognition descriptors stand 2048 bytes apart, as Windows 10 writes them. A reader that steps by whole blocks misses the second one.
