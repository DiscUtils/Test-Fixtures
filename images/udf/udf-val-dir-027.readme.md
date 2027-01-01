# udf-val-dir-027

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

The first entry of a folder is a file and not the parent. The standard asks for the parent entry, but two readers of different origin know that entry by its flag and not by its place, so they read the folder in full. A reader that skips the first entry unseen loses the file `first`.
