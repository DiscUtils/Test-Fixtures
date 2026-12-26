# udf-2k-inv-fid-026

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

Break of UDF-INV-FID-026 (The Directory bit (0x02) of the fileCharacteristics of a non-parent FID is set if and only if the file entry its icb names is a directory): fileCharacteristics of the fileIdentDesc of the FID of name dir1 in directory / = 0x00. Paths are those of the base in the record; here they lie under `/cases/UDF-INV-FID-026`. The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. Readers differ here, and the manifest's `expect` holds the one right answer. One kind of reader shows the folder as a file, as the entry's bit says so.
