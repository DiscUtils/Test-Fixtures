# udf-2k-past-mkudffs-1-0-0b1

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

The first public mkudffs filled in the address of the parent directory in each file entry, which later ones leave empty. Readers ignore it, so this is what to compare with if one does not.
