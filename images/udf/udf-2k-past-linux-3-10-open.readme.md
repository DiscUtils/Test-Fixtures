# udf-2k-past-linux-3-10-open

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 1.50 (minimum read 1.50, minimum write 1.50, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

A folder was deleted under Linux 3.10, which left a link count of 65535 in its entry. No name leads to the entry any more, and a reader should not show it.
