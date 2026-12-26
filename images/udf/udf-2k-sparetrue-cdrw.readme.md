# udf-2k-sparetrue-cdrw

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps sparable; a free space bitmap.

A rewritable disc whose space bitmap covers the partition only, while the spare packets and their tables lie outside it. A reader that computes the size of the partition from the disk gets a different count.
