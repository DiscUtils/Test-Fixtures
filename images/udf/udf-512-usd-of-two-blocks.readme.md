# udf-512-usd-of-two-blocks

**Facts** (generated from the build log and the tally): a 2 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 512-byte blocks; partition maps type1; a free space bitmap.

The descriptor of unallocated space is longer than a block and goes on in the next one. A reader that steps block by block meets data there that is no descriptor.
