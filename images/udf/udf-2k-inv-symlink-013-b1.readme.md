# udf-2k-inv-symlink-013-b1

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

Break of UDF-INV-SYMLINK-013 (The identifier of a type 5 path component is a valid CS0 d-characters string: first byte (compression ID) 8 or 16, and for 16 an even count of following bytes): componentIdent of path component 0 (compression ID byte) of the allocation descriptors of the file entry of path /subject = 0x10. Paths are those of the base in the record; here they lie under `/cases/UDF-INV-SYMLINK-013`. The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. A reader that does not check it reads half a character behind the component's end.
