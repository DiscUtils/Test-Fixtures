# udf-2k-inv-name-002

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

Break of UDF-INV-NAME-002 (A file identifier with compression ID 16 holds an even number of bytes after the compression ID byte (two bytes per character). The exception is the odd count that ends in a lone '?' (0x3F) byte, written by Linux up to v4.5 for a non-BMP character or broken UTF-8 (UDF-NAME-095).): lengthFileIdent of the fileIdentDesc of the FID of name U+0394 'a' in directory / = 4. Paths are those of the base in the record; here they lie under `/cases/UDF-INV-NAME-002`. The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. A reader that does not check it reads half a character behind the name's end.
