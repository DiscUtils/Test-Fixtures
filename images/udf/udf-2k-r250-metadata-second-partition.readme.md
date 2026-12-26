# udf-2k-r250-metadata-second-partition

**Facts** (generated from the build log and the tally): a 4 MiB image; UDF 2.50 (minimum read 2.50, minimum write 2.50, maximum write 2.50) with 2048-byte blocks; partition maps type1, type1, metadata, type1 (the file set on the metadata one); a free space bitmap.

The forms of a metadata partition that hold for a whole volume, made by the field editor because no writer here makes them: the partition lies over the second of two, the metadata file and its mirror have plain File Entries, one folder's entry is damaged in the main copy only, two names point at blocks the metadata file does not record, and one file's data lie on volume 2 of the set. A right reader reads `/first`, `/folder` and `/folder/file` and gives an error for `past`, `unrecorded` and `subject`; Linux differs on `/folder`, which it does not read from the mirror (the mirror is there for a block that cannot be read), and on `subject`, which it fills from sector 1000 of this disk.
