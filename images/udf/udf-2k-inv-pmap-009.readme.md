# udf-2k-inv-pmap-009

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. UDF-INV-PMAP-009: rootDirectoryICB.extLocation.partitionReferenceNum of the fileSetDesc (the file set descriptor) = le16 1 (the volume has one map, numbered 0). The mistake it shows: takes the only partition there is for partition 1 and mounts.

Break of UDF-INV-PMAP-009 (Every logical block address (lb_addr) in a descriptor names a partition reference number smaller than the number of partition maps of the logical volume descriptor): rootDirectoryICB.extLocation.partitionReferenceNum of the fileSetDesc (the file set descriptor) = le16 1 (the volume has one map, numbered 0). The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. A reader that does not check it takes the only partition there is for partition 1 and mounts.
