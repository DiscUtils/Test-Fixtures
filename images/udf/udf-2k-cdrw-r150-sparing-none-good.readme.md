# udf-2k-cdrw-r150-sparing-none-good

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 1.50 (minimum read 1.50, minimum write 1.50, maximum write 2.01) with 2048-byte blocks; partition maps sparable; a free space bitmap.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. UDF-SPARING-039: udf:map.sparable & udf:sparing.valid_tables=0 & !udf:sparing.tag_zero. The mistake it shows: goes on without a table and shows the old text as the file's contents. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

Both sparing tables are damaged, and one file's packet had been moved to a spare one. A reader cannot know where it lies and should report an error. The Linux driver says nothing and shows the old text of that place.
