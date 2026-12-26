# udf-2k-cdr-inv-vat-024

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1, virtual (the file set on the virtual one); no free space map in the partition header.

Break of UDF-INV-VAT-024 (In a VAT 2.00 header lengthHeader equals 152 plus lengthImpUse): lengthImpUse of the virtualAllocationTable20 of the VAT file entry = 4, le16 (lengthHeader at offset 0 kept at 152). The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. A reader that does not check it looks for the entries behind 152 bytes and the length of the use.
