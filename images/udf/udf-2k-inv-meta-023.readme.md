# udf-2k-inv-meta-023

**Facts** (generated from the build log and the tally): a 4 MiB image; UDF 2.50 (minimum read 2.50, minimum write 2.50, maximum write 2.50) with 2048-byte blocks; partition maps type1, metadata (the file set on the metadata one); a free space bitmap.

Break of UDF-INV-META-023 (The metadata mirror file holds the same content as the metadata file: every logical block of the metadata partition that is in use reads the same from either file): extPosition of the short_ad of the allocation descriptors of the extendedFileEntry of the metadata mirror file entry = le32 a free block of the physical partition chosen by the builder (content not copied). The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. Readers differ here, and the manifest's `expect` holds the one right answer. One kind of reader goes by the mirror, whose blocks do not hold the metadata, and refuses the volume.
