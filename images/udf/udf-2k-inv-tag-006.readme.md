# udf-2k-inv-tag-006

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. UDF-INV-TAG-006: tagIdent of the fileSetDesc (the file set descriptor) (tag, bytes 0-15) = le16 1. The mistake it shows: opens the volume with missing or wrong names or contents. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

Break of UDF-INV-TAG-006 (A descriptor read where a given type is required has the tag identifier of that type (PVD 1, partition descriptor 5, file set descriptor 256, anchor 2)): tagIdent of the fileSetDesc (the file set descriptor) (tag, bytes 0-15) = le16 1. The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. A reader that does not check it takes the block for a file set descriptor although its tag names another kind.
