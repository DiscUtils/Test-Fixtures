# udf-val-block-004

**Facts** (generated from the build log and the tally): a 16 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 4096-byte blocks; partition maps type1; a free space bitmap.

The plain volume with blocks of 4096 bytes. Each recognition descriptor takes a whole block, so a reader that steps by 2048 bytes meets an empty half between them.
