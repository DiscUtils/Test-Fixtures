# udf-2k-cdrw-volume-edit-4

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps sparable; a free space bitmap.

Several packets are replaced at once, and the root directory lies in the second. A reader has to search the whole table, not just its first entry.
