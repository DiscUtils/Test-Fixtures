# udf-2k-other-label-past-mkudffs-1-0-0b3

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

A label with letters outside ASCII, which an early mkudffs cut off and stored with length zero. A reader shows an empty label or the part that is left; it should not fail.
