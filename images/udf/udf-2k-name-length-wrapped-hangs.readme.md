# udf-2k-name-length-wrapped-hangs

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

A name of 257 bytes whose length byte wrapped to 1, as Linux up to 4.4 stored it. The entry itself is as long as the whole name, so the two lengths disagree. The field editor wrote the bytes, because the old kernel overruns a buffer when it makes such a name and crashed both times it was tried. The current driver never finishes listing the folder; a sound reader ends with an error or uses the longer length.
