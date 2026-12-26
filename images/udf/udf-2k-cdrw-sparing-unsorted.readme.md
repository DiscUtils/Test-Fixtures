# udf-2k-cdrw-sparing-unsorted

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps sparable; a free space bitmap.

A rewritable disc whose sparing table lists its packets out of order. The standard wants them sorted, so a reader may search by halves and miss an entry that is there.
