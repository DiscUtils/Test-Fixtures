# udf-2k-r250-bdr-read-only-only

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.50 (minimum read 2.50, minimum write 2.50, maximum write 2.50) with 2048-byte blocks; partition maps type1, virtual (the file set on the virtual one); no free space map in the partition header.

A recordable Blu-ray disc: revision 2.50 with a virtual partition and no metadata partition. A reader that expects a metadata partition from the revision number fails here.
