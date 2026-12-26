# udf-2k-r250-metadata-meta-unobserved-2

**Facts** (generated from the build log and the tally): a 4 MiB image; UDF 2.50 (minimum read 2.50, minimum write 2.50, maximum write 2.50) with 2048-byte blocks; partition maps type1, metadata (the file set on the metadata one); a free space bitmap.

The metadata file has two pieces, and the root directory is in the second. A reader that takes it for one piece finds no root. The folder /crossing has 169 names and lies across the two pieces, and the two blocks behind the first piece on the disk hold entries named `wrong-NNN`. A reader has to map each of the folder's blocks by itself. Linux does not: it lists `named-001` to `named-084` and then the `wrong` names.
