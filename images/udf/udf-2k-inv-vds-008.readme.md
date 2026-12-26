# udf-2k-inv-vds-008

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF with 2048-byte blocks; no free space map in the partition header.

Break of UDF-INV-VDS-008 (A descriptor's tagLocation equals the number of the block that holds it): tagLocation of the primaryVolDesc of the descriptor with tag identifier 1 at position 0 of the main volume descriptor sequence = le32 tagLocation + 1; tagLocation of the primaryVolDesc of the descriptor with tag identifier 1 at position 0 of the reserve volume descriptor sequence = le32 (tagLocation of the main PVD, as built) + 1. The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. A reader that does not check it takes a primary volume descriptor whose tag names another block.
