# udf-2k-inv-fid-035

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

Break of UDF-INV-FID-035 (The icb of a parent FID names the directory's real parent directory (the root's parent FID names the root)): icb.logicalBlockNum of the fileIdentDesc of the parent FID (characteristics 0x0A, empty name) in directory /dir1 = le32: logicalBlockNum of the icb of the FID of name dir1 in directory /. Paths are those of the base in the record; here they lie under `/cases/UDF-INV-FID-035`. The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. Readers differ here, and the manifest's `expect` holds the one right answer. One kind of reader goes to the wrong folder with `..`. Linux does not show this, so only the standard speaks for the right answer.
