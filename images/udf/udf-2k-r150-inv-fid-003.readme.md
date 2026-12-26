# udf-2k-r150-inv-fid-003

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 1.50 (minimum read 1.50, minimum write 1.50, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

Break of UDF-INV-FID-003 (Every file identifier descriptor in a directory's stream has tag identifier 257 (TAG_IDENT_FID)): descTag.tagIdent of the fileIdentDesc of the FID of name a in directory / = le16 0 (was 0x0101; stream offset 40; a zeroed descriptor). Paths are those of the base in the record; here they lie under `/cases/UDF-INV-FID-003`. The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. A reader that does not check it lists the entries in front of the broken one without an error, or never ends the listing, as Linux 7.3.
