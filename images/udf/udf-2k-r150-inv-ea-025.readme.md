# udf-2k-r150-inv-ea-025

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 1.50 (minimum read 1.50, minimum write 1.50, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

Break of UDF-INV-EA-025 (ApplicationAttributesLocation of the extended attribute header is not less than ImplementationAttributesLocation): appAttrLocation of the extendedAttrHeaderDesc of the file entry of path /f = le32 24. Paths are those of the base in the record; here they lie under `/cases/UDF-INV-EA-025`. The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. Linux takes it. A reader that is too strict refuses the file as the first area would have a negative length. Linux does not show this, so only the standard speaks for the right answer.
