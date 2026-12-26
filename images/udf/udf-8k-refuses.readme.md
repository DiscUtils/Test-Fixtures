# udf-8k-refuses

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 8192-byte blocks; partition maps type1; a free space bitmap.

Blocks of 8192 bytes, larger than the driver here can take, so it does not open the volume. The standard sets no such limit; a reader that has none can open it.
