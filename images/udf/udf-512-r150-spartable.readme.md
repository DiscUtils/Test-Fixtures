# udf-512-r150-spartable

**Facts** (generated from the build log and the tally): a 4 MiB image; UDF 1.50 (minimum read 1.50, minimum write 1.50, maximum write 2.01) with 512-byte blocks; partition maps sparable; a free space bitmap.

With blocks of 512 bytes, mkudffs places the spare packets where no packet begins. One file's packet was moved to such a place. The address in the table is right as it stands, and a reader must not round it.
