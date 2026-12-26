# udf-2k-inv-fid-027

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

Break of UDF-INV-FID-027 (When bit 3 (sorted, 0x0008) of a directory's ICB tag flags is set, its FIDs are in ascending byte order of their identifiers): icbTag.flags of the extendedFileEntry of path / (the root directory, EFE tag 266 on this base) = flags | 0x0008. Paths are those of the base in the record; here they lie under `/cases/UDF-INV-FID-027`. The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. Readers differ here, and the manifest's `expect` holds the one right answer. One kind of reader searches the entries by halves, as the folder says they are sorted, and does not find a name that is there.
