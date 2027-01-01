# udf-chk-tag-003

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF with 2048-byte blocks; no free space map in the partition header.

UDF-CHK-TAG-003 (descVersion of the primaryVolDesc (tag identifier 1) at position 0 of the main volume descriptor sequence (tag, bytes 0-15) = le16 1; descVersion of the primaryVolDesc (tag identifier 1) at position 0 of the reserve volume descriptor sequence (tag, bytes 0-15) = le16 1.): descVersion of the primaryVolDesc (tag identifier 1) at position 0 of the main volume descriptor sequence (tag, bytes 0-15) = le16 1; descVersion of the primaryVolDesc (tag identifier 1) at position 0 of the reserve volume descriptor sequence (tag, bytes 0-15) = le16 1. The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. A reader that does not check it takes a primary volume descriptor of tag version 1.
