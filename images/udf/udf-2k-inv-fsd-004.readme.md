# udf-2k-inv-fsd-004

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. UDF-INV-FSD-004: icbTag.fileType of the extendedFileEntry of path / (the root; EFE tag 266 on this base, a tag 261 file entry has the same offset) = 5 (regular file). The mistake it shows: shows a regular file or an empty directory as its root, without an error. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

Break of UDF-INV-FSD-004 (The rootDirectoryICB of the file set descriptor names a file entry (tag 261 or 266) whose ICB file type is directory (4)): icbTag.fileType of the extendedFileEntry of path / (the root; EFE tag 266 on this base, a tag 261 file entry has the same offset) = 5 (regular file). Paths are those of the base in the record; here they lie under `/cases/UDF-INV-FSD-004`. The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. A reader that does not check it mounts with a file as its root.
