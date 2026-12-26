# udf-2k-r150-inv-icb-003

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 1.50 (minimum read 1.50, minimum write 1.50, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

Break of UDF-INV-ICB-003 (The strategyType of an ICB tag is 4 or 4096; 0, 1, 2, 3 and every other value do not occur on a valid image (UDF restricts ECMA-167's strategy types to these two)): icbTag.strategyType of the fileEntry (the file entry of path /f1) = le16 0. Paths are those of the base in the record; here they lie under `/cases/UDF-INV-ICB-003`. The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. A reader that does not check it takes strategy 0 for strategy 4 and opens the file.
