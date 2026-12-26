# udf-2k-cdrw-inv-stream-008

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps sparable; a free space bitmap.

Break of UDF-INV-STREAM-008 (Every named stream (the entry named by a FID of a stream directory) has ICB tag file type 5): icbtag.fileType of the extendedFileEntry of the file entry of the stream named '*UDF Non-Allocatable Space' (EFE; the ICB its FID in the stream directory names) = 00 (unspecified; the base value is 05). The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. Linux takes it. A reader that is too strict refuses the stream for its file type. Linux does not show this, so only the standard speaks for the right answer.
