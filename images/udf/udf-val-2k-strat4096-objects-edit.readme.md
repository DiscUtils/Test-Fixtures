# udf-val-2k-strat4096-objects-edit

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

Files with ICB strategy 4096 whose entry was replaced: the current one is reached through indirect entries, up to a chain of 1024. A reader that stops at the first entry shows an outdated file. One file has a chain of three entries, first a file entry, then two extended file entries, each with data of its own: the last one, of 1000 bytes, is the file.
