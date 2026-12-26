# udf-2k-inv-pmap-017

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

Break of UDF-INV-PMAP-017 (The access type of a partition descriptor is one of the defined values 0 to 4 (none, read-only, write-once, rewritable, overwritable)): accessType of the partitionDesc of the main volume descriptor sequence (tag identifier 5) = le32 5; accessType of the partitionDesc of the reserve volume descriptor sequence (tag identifier 5) = le32 5. The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. Linux takes it. A reader that is too strict refuses the volume for an access type that is not defined. Linux is partly wrong: the driver takes an access type that is not defined for a writable one; the data is right.
