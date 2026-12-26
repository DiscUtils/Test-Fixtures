# udf-2k-inv-directory-010

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

Break of UDF-INV-DIRECTORY-010 (The first file identifier descriptor of every directory is the parent FID: parent bit (0x08) set, lengthFileIdent 0): fileCharacteristics of the fileIdentDesc of the FID of empty name (the parent FID, first in the stream) in directory / = hex 02 (was 0A: parent bit cleared, directory bit kept). Paths are those of the base in the record; here they lie under `/cases/UDF-INV-DIRECTORY-010`. The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. A reader that does not check it shows the entry without a name, or stops the listing there; the driver leaves it out.
