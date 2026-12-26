# udf-2k-space-unalloctable-inv-space-004

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space table.

Break of UDF-INV-SPACE-004 (When partitionHeaderDesc.unallocSpaceTable has a non-zero extLength, its extPosition names a block that holds a valid unallocated space entry (tag identifier 263; Linux also accepts 261 and 266) at that partition position): descTag.tagIdent of the unallocSpaceEntry of partition 0 (the space bitmap descriptor (or unallocated space entry) of partition 0) = le16 0x0108. The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. Readers differ here, and the manifest's `expect` holds the one right answer. One kind of reader mounts although the table of free space is a descriptor of another kind.
