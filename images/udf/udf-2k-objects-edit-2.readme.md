# udf-2k-objects-edit-2

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

A list of extents linked backwards as well as forwards, a Macintosh resource fork as a stream, and a symlink with an extent it does not need. All three are read easily by a reader that ignores what it does not need. The stream directory of that file has a parent entry without the directory bit and carries the file's own unique ID, as the standard has it.
