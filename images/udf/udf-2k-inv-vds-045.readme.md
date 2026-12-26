# udf-2k-inv-vds-045

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

Break of UDF-INV-VDS-045 (LVD domainIdent flags byte has the dirty bit (bit 0) clear): domainIdent of the logicalVolDesc of the descriptor with tag identifier 6 at position 1 of the main volume descriptor sequence = 0x01; domainIdent of the logicalVolDesc of the descriptor with tag identifier 6 at position 1 of the reserve volume descriptor sequence = 0x01. The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. A reader that does not check it writes to a volume that is marked as changed by a system that did not know its domain.
