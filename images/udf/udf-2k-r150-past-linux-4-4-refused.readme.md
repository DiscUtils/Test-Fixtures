# udf-2k-r150-past-linux-4-4-refused

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 1.50 (minimum read 1.50, minimum write 1.50, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

A file whose list of pieces was damaged by Linux up to 4.4: after a cut and a new write the entry says that it holds one descriptor more than has room. The file cannot be opened any more, and the rest of the volume is as before.
