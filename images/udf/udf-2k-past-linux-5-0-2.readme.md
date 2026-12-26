# udf-2k-past-linux-5-0-2

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

The last blocks of a file lie behind the end of the partition, because an old map of free blocks offered them. The data is there, and a reader that checks the limits loses the end of the file.
