# udf-2k-anchor-512-other

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

A volume with an extra anchor at block 512, which leads to other descriptors. That place is not one the standard names, so a reader that tries it must not prefer it: it would show a volume with another name.
