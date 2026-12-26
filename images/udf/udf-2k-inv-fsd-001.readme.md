# udf-2k-inv-fsd-001

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. UDF-INV-FSD-001: rootDirectoryICB.extLength of the fileSetDesc (the file set descriptor) = le32 0. The mistake it shows: takes the length 0 for an empty root and shows an empty volume without an error. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

Break of UDF-INV-FSD-001 (The rootDirectoryICB of the file set descriptor has a nonzero extLength, so the root directory is recorded): rootDirectoryICB.extLength of the fileSetDesc (the file set descriptor) = le32 0. The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. Readers differ here, and the manifest's `expect` holds the one right answer. One kind of reader takes the root for missing, as its length is 0.
