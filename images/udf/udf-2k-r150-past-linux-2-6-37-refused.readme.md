# udf-2k-r150-past-linux-2-6-37-refused

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 1.50 (minimum read 1.50, minimum write 1.50, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

A folder that Linux 2.6.37 damaged itself: it merged two extents and then wrote the shorter, older one back. The size still counts a second block that no extent holds. The current driver never finishes listing the folder; a sound reader reports an error for it, or gives the names of the first block together with one.
