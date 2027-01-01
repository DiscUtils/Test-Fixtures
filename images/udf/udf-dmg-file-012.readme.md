# udf-dmg-file-012

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 1.50 (minimum read 1.50, minimum write 1.50, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

UDF-DMG-FILE-012 (informationLength of the fileEntry (the file entry of path /f1 (FE and EFE: same offset)) = le64 informationLength * 2.): informationLength of the fileEntry (the file entry of path /f1 (FE and EFE: same offset)) = le64 informationLength * 2. Paths are those of the base in the record; here they lie under `/cases/UDF-INV-FE-012`. The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. Readers differ here, and the manifest's `expect` holds the one right answer. One kind of reader ends the file at the last extent, or refuses it; the driver gives the rest of the block and then zeros, and warns.
