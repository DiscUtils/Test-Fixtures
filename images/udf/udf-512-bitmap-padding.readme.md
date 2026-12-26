# udf-512-bitmap-padding

**Facts** (generated from the build log and the tally): a 1500 KiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 512-byte blocks; partition maps type1; a free space bitmap.

The free-space bitmap has bits set behind the last block of the partition. They mean nothing, and a reader that counts them reports more free space than there is.
