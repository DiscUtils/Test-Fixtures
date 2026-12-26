# udf-2k-past-linux-2-6-12

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

A volume as Linux 2.6.12 left it, with three faults that later drivers no longer make. A file's block count is smaller than what its extents hold, because the driver took the freed descriptor block off a count that never had it. A directory's extents end before its size, so a reader that stops at the recorded length misses most of its files; the current driver reads whole blocks and finds them all. A time just before 1970 is stored with negative fields.
