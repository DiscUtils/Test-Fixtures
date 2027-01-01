# udf-val-2k-r250-metadata

**Facts** (generated from the build log and the tally): a 4 MiB image; UDF 2.50 (minimum read 2.50, minimum write 2.50, maximum write 2.50) with 2048-byte blocks; partition maps type1, metadata (the file set on the metadata one); a free space bitmap.

A volume with a metadata partition, which no writer here makes: the field editor builds it from a UDF 2.01 volume of mkudffs. The file set, both directories and the file entry lie in the metadata file and the data of the one file in the physical partition, so a reader has to follow two partition references for one path. The mirror file holds the same blocks. The driver opens it read-only only. The folder /short has its entry and its list of names in two different blocks of the metadata partition, so the address in the entry is a block of that partition: a reader that takes it for a block of the physical partition lists `wrong` where the folder holds `right`.
