# udf-2k-cdrw-sparing-refuses

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps sparable; a free space bitmap.

Sparing tables of the size that NetBSD's tools write. The Linux driver refuses a table larger than a block; a reader that goes by the number of entries in the table can open the volume and read every file.
