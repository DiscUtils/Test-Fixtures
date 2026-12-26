# udf-2k-inv-symlink-001-b0

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

Break of UDF-INV-SYMLINK-001 (The path components of a symlink lie inside its data: each component's 4-byte header and the lengthComponentIdent bytes of identifier after it end at or before informationLength): lengthComponentIdent of the pathComponent (path component 0 of the file data of the symlink at path P (in-ICB data or extent data)) = hex 08. Paths are those of the base in the record; here they lie under `/cases/UDF-INV-SYMLINK-001`. The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. A reader that does not check it shows the link's target with one byte from behind its data.
