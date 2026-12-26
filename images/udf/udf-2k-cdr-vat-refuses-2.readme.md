# udf-2k-cdr-vat-refuses-2

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1, virtual (the file set on the virtual one); no free space map in the partition header.

An extended attribute space lies before the allocation table in its file entry. The driver here does not step over it and cannot open the volume; another reader can.
