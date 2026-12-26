# udf-2k-r150-inv-ea-024

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 1.50 (minimum read 1.50, minimum write 1.50, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

Break of UDF-INV-EA-024 (ImplementationAttributesLocation of the extended attribute header is not inside the 24-byte header: it is 0xFFFFFFFF or at least 24): impAttrLocation of the extendedAttrHeaderDesc of the file entry of path P = le32 16. Paths are those of the base in the record; here they lie under `/cases/UDF-INV-EA-024`. The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. Readers differ here, and the manifest's `expect` holds the one right answer. One kind of reader takes the header itself for the first attribute.
