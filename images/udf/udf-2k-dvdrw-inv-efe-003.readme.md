# udf-2k-dvdrw-inv-efe-003

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps sparable; a free space bitmap.

Break of UDF-INV-EFE-003 (The streamDirectoryICB of an extended file entry that is itself a named stream or a stream directory has extLength 0): streamDirectoryICB.extLength of the extendedFileEntry of the '*UDF Non-Allocatable Space' stream in the system stream directory (EFE) = le32 block size. The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. A reader that does not check it does not open the stream, as its own stream directory is none. Linux does not show this, so only the standard speaks for the right answer.
