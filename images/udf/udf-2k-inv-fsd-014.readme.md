# udf-2k-inv-fsd-014

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

Break of UDF-INV-FSD-014 (A non-zero streamDirectoryICB of the file set descriptor (offset 464) names a file entry of file type 13 (stream directory)): streamDirectoryICB.extLocation.logicalBlockNum of the fileSetDesc (the file set descriptor) = logicalBlockNum of rootDirectoryICB (offset 404, 4 bytes). The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. A reader that does not check it opens a file entry as the volume's stream directory. Linux does not show this, so only the standard speaks for the right answer.
