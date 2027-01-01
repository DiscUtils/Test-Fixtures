# udf-val-revision-004

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 1.02 (minimum read 1.02, minimum write 1.02, maximum write 2.01) with 2048-byte blocks; partition maps sparable; a free space bitmap.

A combination only an early mkudffs made: revision 1.02 with a sparable partition, which came with 1.50. The current tool refuses to write it.
