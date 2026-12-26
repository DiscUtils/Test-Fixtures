# udf-512-spartable-refuses

**Facts** (generated from the build log and the tally): a 4 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 512-byte blocks; partition maps sparable; a free space bitmap.

A volume with sparing tables on a hard disk, where mkudffs makes packets of one block and long tables. One file's blocks were all moved to spare ones, and the last of their entries lie in the table's second block. The Linux driver refuses tables larger than a block; a reader can show the file.
