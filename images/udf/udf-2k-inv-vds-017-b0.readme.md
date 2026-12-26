# udf-2k-inv-vds-017-b0

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

Break of UDF-INV-VDS-017 (A dstring field of a volume descriptor starts with a compression id of 8 or 16 (or is all zero, empty) and its last byte holds a length that is less than the field size): volIdent[0] (compression id) of the primaryVolDesc (tag identifier 1) at position 0 of the main volume descriptor sequence = 0x09; volIdent[0] (compression id) of the primaryVolDesc (tag identifier 1) at position 0 of the reserve volume descriptor sequence = 0x09. The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. A reader that does not check it shows bytes of an unknown compression code.
