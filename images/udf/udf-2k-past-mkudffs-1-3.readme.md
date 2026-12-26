# udf-2k-past-mkudffs-1-3

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

The layout mkudffs used up to 1.3, with the main sequence directly behind the anchor and a space bitmap without a CRC. Volumes formatted by it are still around, and a reader that insists on a CRC refuses them.
