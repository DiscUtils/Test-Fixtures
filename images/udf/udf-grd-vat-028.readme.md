# udf-grd-vat-028

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1, virtual (the file set on the virtual one); no free space map in the partition header.

UDF-GRD-VAT-028 (the virtual allocation table made one entry longer, entry 2 = 0xFFFFFFFF, and an entry /unused in the root whose ICB is virtual block 2.): VAT entry of virtual block 2 of the data block of the VAT file entry (the extent its long_ad points to; the VAT header starts at 0) = le32: 0xFFFFFFFF. The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. A reader that does not check it takes 0xFFFFFFFF for a block number and reads outside the volume.
