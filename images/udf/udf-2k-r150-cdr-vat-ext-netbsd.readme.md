# udf-2k-r150-cdr-vat-ext-netbsd

**Facts** (generated from the build log and the tally): a 4 MiB image; UDF 1.50 (minimum read 1.50, minimum write 1.50, maximum write 1.50) with 2048-byte blocks; partition maps type1, virtual (the file set on the virtual one); no free space map in the partition header.

A write-once disc whose table carries the volume's name and counts in an attribute, laid out as NetBSD writes it. The fields do not lie where udftools looks for them, so it calls the attribute damaged and falls back to the descriptors.
