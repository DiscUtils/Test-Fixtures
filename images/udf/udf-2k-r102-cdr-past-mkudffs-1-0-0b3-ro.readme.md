# udf-2k-r102-cdr-past-mkudffs-1-0-0b3-ro

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 1.02 (minimum read 1.02, minimum write 1.02, maximum write 1.02) with 2048-byte blocks; partition maps type1, virtual (the file set on the type1 one); no free space map in the partition header.

An early mkudffs gave a volume of revision 1.02 an allocation table, which only later revisions have. The driver cannot load it and refuses the volume.
