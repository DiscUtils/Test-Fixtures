# udf-2k-inv-vds-054-b1

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 with 2048-byte blocks; partition maps type1; a free space bitmap.

Break of UDF-INV-VDS-054 (The LVD's integritySeqExt names an extent of non-zero length whose first block holds an LVID (tag identifier 9)): integritySeqExt of the logicalVolDesc of the descriptor with tag identifier 6 at position 1 of the main volume descriptor sequence = tagLocation of the PVD of the main volume descriptor sequence; integritySeqExt of the logicalVolDesc of the descriptor with tag identifier 6 at position 1 of the reserve volume descriptor sequence = tagLocation of the PVD of the main volume descriptor sequence. The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. A reader that does not check it takes another descriptor for the integrity descriptor.
