# udf-2k-warn-continue

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

The volume's name in 16-bit letters has half a letter too much, as mkudffs writes it. A reader should show the name without the rest.
