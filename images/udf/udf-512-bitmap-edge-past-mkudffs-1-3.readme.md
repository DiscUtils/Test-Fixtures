# udf-512-bitmap-edge-past-mkudffs-1-3

**Facts** (generated from the build log and the tally): a 2268 KiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 512-byte blocks; partition maps type1; a free space bitmap.

The free space bitmap needs a little more room than its address says, a fault of mkudffs up to 1.3 at certain sizes. The last bits are there but outside the stated length.
