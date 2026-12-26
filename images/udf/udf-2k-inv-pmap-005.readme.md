# udf-2k-inv-pmap-005

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

Break of UDF-INV-PMAP-005 (mapTableLength of the logical volume descriptor is at most the logical block size minus 440): mapTableLength of the logicalVolDesc (the descriptor with tag identifier 6 at position 1 of the main volume descriptor sequence) = le32: logical block size - 439; mapTableLength of the logicalVolDesc (the descriptor with tag identifier 6 at position 1 of the reserve volume descriptor sequence) = le32: logical block size - 439. The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. Readers differ here, and the manifest's `expect` holds the one right answer. One kind of reader reads maps past the end of the descriptor's block.
