# udf-2k-cdr-inv-vat-025-b1

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1, virtual (the file set on the virtual one); no free space map in the partition header.

Break of UDF-INV-VAT-025 (In a VAT 2.00 header previousVATICBLoc is 0xFFFFFFFF or the location of an earlier VAT file entry (a lower block than this one), never this block or a later one): previousVATICBLoc of the virtualAllocationTable20 of the VAT file entry = the logical block number of the VAT file entry plus 1, le32. The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. A reader that does not check it refuses the volume, as there is no table where this one names the previous.
