# udf-2k-cdr-closed-read-only-only

**Facts** (generated from the build log and the tally): a 1028 KiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1, virtual (the file set on the virtual one); no free space map in the partition header.

A write-once disc that was closed: it has a second anchor before its end, and the table's entry behind that. A reader that expects an anchor in the last block has to keep looking.
