# udf-val-extent-012

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

A list of extents ends with a descriptor of length zero, as the standard allows, and the room behind it holds a further descriptor that names another file's block. The file is as long as the extents before the end. A reader that walks on finds more data than the file has.
