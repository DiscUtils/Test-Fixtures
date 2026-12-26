# udf-2k-unalloctable-empty-first

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space table.

The table of free space begins with an extent that is used up, as the driver leaves it. A length of 0 ends such a table only when the type is 0 too, so a reader that stops there finds no free space.
