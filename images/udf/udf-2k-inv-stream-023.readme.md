# udf-2k-inv-stream-023

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

Break of UDF-INV-STREAM-023 (A non-null streamDirectoryICB of an extended file entry or of the file set descriptor names a block inside a partition of the volume, and that block holds a file entry or extended file entry (tag identifier 261 or 266)): streamDirectoryICB.extLocation of the fileSetDesc = lb_addr: logicalBlockNum le32 = 0xFFFFFF00, partitionReferenceNum le16 = 0. The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. Linux takes it. A reader that is too strict refuses the volume, as its streams lie behind the partition. Linux does not show this, so only the standard speaks for the right answer.
