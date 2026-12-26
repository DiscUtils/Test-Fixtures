# udf-2k-inv-tag-001

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

Break of UDF-INV-TAG-001 (Byte 5 (reserved) of a descriptor tag is #00): reserved of the primaryVolDesc (tag identifier 1) at position 0 of the main volume descriptor sequence (tag, bytes 0-15) = 1; reserved of the primaryVolDesc (tag identifier 1) at position 0 of the reserve volume descriptor sequence (tag, bytes 0-15) = 1. The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. Linux takes it. A reader that is too strict refuses the descriptor for a reserved byte.
