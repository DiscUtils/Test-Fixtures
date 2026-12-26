# udf-2k-inv-symlink-007

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

Break of UDF-INV-SYMLINK-007 (A type 5 (name) path component has lengthComponentIdent of at least 1: it carries a compression ID byte and a non-empty name): lengthComponentIdent of the pathComponent (path component 0 of the file data of the symlink at path /link (in-ICB data or extent data)) = hex 00. Paths are those of the base in the record; here they lie under `/cases/UDF-INV-SYMLINK-007`. The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. A reader that does not check it shows the link without a target.
