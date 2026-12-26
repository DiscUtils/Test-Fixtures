# udf-2k-inv-name-004

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

Break of UDF-INV-NAME-004 (A compressed-Unicode (compression ID 16) file identifier does not contain the byte-order marks U+FEFF or U+FFFE): first character of the 16-bit name of the fileIdent of the FID of name U+0394 'a' in directory / = FEFF. Paths are those of the base in the record; here they lie under `/cases/UDF-INV-NAME-004`. The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. Readers differ here, and the manifest's `expect` holds the one right answer. One kind of reader drops the byte order mark from the name.
