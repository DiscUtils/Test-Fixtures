# udf-val-space-005

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 1.50 (minimum read 1.50, minimum write 1.50, maximum write 2.01) with 2048-byte blocks; partition maps sparable; a free space bitmap.

A rewritable disc without extended file entries. The blocks set aside then belong to a hidden file in the root directory instead of a system stream, and a reader should not list it as an ordinary file.
