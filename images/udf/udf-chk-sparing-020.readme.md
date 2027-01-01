# udf-chk-sparing-020

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 1.50 (minimum read 1.50, minimum write 1.50, maximum write 2.01) with 2048-byte blocks; partition maps sparable; a free space bitmap.

Both sparing tables carry a changed 19th identifier byte while a file's first packet lives at a spare packet, so that only a table that is accepted gives the file's bytes. It is the image on which Linux's 18-byte identifier compare (super.c:1432-1434) was seen to accept the tables.
