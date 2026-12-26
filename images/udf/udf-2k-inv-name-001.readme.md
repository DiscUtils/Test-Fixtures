# udf-2k-inv-name-001

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

Break of UDF-INV-NAME-001 (The first byte of a file identifier (the compression ID of its compressed Unicode d-characters) is 8 or 16, except that a File Identifier Descriptor with the deleted bit set may use 254 or 255 (UDF 2.00 and later; UDF-FID-274).): compression ID of the fileIdent of the FID of name 'a' in directory / = 0x09. Paths are those of the base in the record; here they lie under `/cases/UDF-INV-NAME-001`. The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. A reader that does not check it shows a name of an unknown compression code.
