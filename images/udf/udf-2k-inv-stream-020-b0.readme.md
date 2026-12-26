# udf-2k-inv-stream-020-b0

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

Break of UDF-INV-STREAM-020 (Every FID of a stream directory has tag identifier 257, a valid tag checksum and descriptor CRC, and lies whole inside the stream directory's information length): descTag.tagIdentifier of the fileIdentDesc of the parent FID of the stream directory named by the file set descriptor's streamDirectoryICB = le16 0. The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. Readers differ here, and the manifest's `expect` holds the one right answer. One kind of reader refuses the volume, as its stream directory cannot be read. Linux does not show this, so only the standard speaks for the right answer.
