# udf-2k-past-mkudffs-1-0-0b1-warn

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

An early mkudffs wrote the name of the file set over the texts behind it, also over the mark that the volume follows UDF. Linux opens it for reading only.
