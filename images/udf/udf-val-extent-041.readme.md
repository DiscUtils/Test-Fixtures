# udf-val-extent-041

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 1.50 (minimum read 1.50, minimum write 1.50, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

UDF-VAL-EXTENT-041: the first block of a file was rewritten elsewhere, as wrudf does after a verify error, and its old place is zeroed. A reader that takes the two extents as contiguous shows zeros for the first 2048 bytes.
