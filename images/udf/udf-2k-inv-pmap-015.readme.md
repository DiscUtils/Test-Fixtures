# udf-2k-inv-pmap-015

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

Break of UDF-INV-PMAP-015 (numPartitionMaps of the logical volume descriptor equals the number of maps the map table holds): numPartitionMaps of the logicalVolDesc of the main volume descriptor sequence (tag identifier 6) = le32 1 (the table still holds two maps, mapTableLength stays 12); numPartitionMaps of the logicalVolDesc of the reserve volume descriptor sequence (tag identifier 6) = le32 1 (the table still holds two maps, mapTableLength stays 12). The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. Linux takes it. A reader that is too strict refuses the volume, as its table holds more maps than it counts.
