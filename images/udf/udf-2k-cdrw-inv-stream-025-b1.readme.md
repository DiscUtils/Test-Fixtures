# udf-2k-cdrw-inv-stream-025-b1

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps sparable; a free space bitmap.

Break of UDF-INV-STREAM-025 (The FID of a named stream in a stream directory has neither the parent bit (0x08) nor the directory bit (0x02) in its file characteristics): fileCharacteristics of the fileIdentDesc of the FID of name '*UDF Non-Allocatable Space' in the stream directory named by the file set descriptor's streamDirectoryICB = 0x18 (metadata | parent). The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. Readers differ here, and the manifest's `expect` holds the one right answer. One kind of reader takes the stream for the parent and leaves it out.
