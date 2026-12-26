# udf-2k-past-linux-5-0-read-only-only

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 with 2048-byte blocks; partition maps type1; a free space bitmap.

The integrity descriptor has a wrong checksum, as Linux up to 5.0 could leave it after a crash. A reader should not trust its numbers.
