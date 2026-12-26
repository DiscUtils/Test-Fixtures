# udf-2k-r150-objects-edit-refused

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 1.50 (minimum read 1.50, minimum write 1.50, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

Two objects of revision 1.50 that the driver does not read as recorded: extended allocation descriptors, and an attribute too close to the end of its space.
