# udf-2k-cdrw-volume-edit

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps sparable; a free space bitmap.

A rewritable disc on which one packet went bad: the sparing table sends its blocks to a spare packet. A reader that ignores the table returns the wrong data without an error.
