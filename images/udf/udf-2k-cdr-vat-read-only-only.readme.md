# udf-2k-cdr-vat-read-only-only

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1, virtual (the file set on the virtual one); no free space map in the partition header.

The header of the allocation table has a part for the implementation's own use, so the entries begin later than usual. A reader that takes a fixed header length reads wrong block numbers without noticing.
