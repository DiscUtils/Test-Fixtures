# udf-2k-unalloctable-volume-edit-3

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space table.

The table of free space is empty, as on a full volume. A reader should report no free space and not treat it as a fault.
