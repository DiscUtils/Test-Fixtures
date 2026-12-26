# udf-2k-cdrw-r150-sparing-tags-zero

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 1.50 (minimum read 1.50, minimum write 1.50, maximum write 2.01) with 2048-byte blocks; partition maps sparable; a free space bitmap.

Both sparing tables have a descriptor tag of zeros (UDF 1.50 says only that the tag contains 0), and one file's packet was moved to a spare one. The Linux driver skips both tables and shows the old text; a reader that takes the tables by their identifier shows the file's data. That is the right answer: at 1.50 the standard wants these zeros and tells the table by its identifier.
