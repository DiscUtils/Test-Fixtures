# udf-2k-r150-cdr-objects-refuses-4

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 1.50 (minimum read 1.50, minimum write 1.50, maximum write 1.50) with 2048-byte blocks; partition maps type1, virtual (the file set on the virtual one); no free space map in the partition header.

A write-once disc of revision 1.50 whose table carries an extended attribute as another system's driver would write it: an empty one, followed by one that only fills space. A reader that expects an identifier in each gets lost.
