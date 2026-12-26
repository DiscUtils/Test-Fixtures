# udf-2k-empty-names-past-mkudffs-1-3

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

Every name of the volume was given as empty text, which mkudffs up to 1.3 wrote as an encoding byte with no characters behind it. A reader must show an empty name and not fail on the short field.
