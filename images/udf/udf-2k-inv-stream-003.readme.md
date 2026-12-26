# udf-2k-inv-stream-003

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

Break of UDF-INV-STREAM-003 (A stream directory ICB (streamDirectoryICB of a file's EFE or of the file set descriptor) of non-zero length names a file entry whose ICB tag fileType is 13 (ICBTAG_FILE_TYPE_STREAMDIR)): icbtag.fileType of the extendedFileEntry of the file entry of the stream directory named by the FSD streamDirectoryICB (EFE) = 05 (regular file) in place of 0D. The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. A reader that does not check it opens a plain file as the stream directory and shows a stream. Linux does not show this, so only the standard speaks for the right answer.
