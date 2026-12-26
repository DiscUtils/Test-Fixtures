# udf-2k-inv-tag-002

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF with 2048-byte blocks; no free space map in the partition header.

Break of UDF-INV-TAG-002 (The descVersion field of a descriptor tag is 2 or 3; the writer-made exceptions are the unallocated space entry linux v2.6.34 to v4.1 rewrites with tag version 0 (UDF-SPACE-071) and the terminating descriptor wrudf writes after its LVID in the integrity sequence, with descVersion 0 (a variant of UDF-LVID-124)): descVersion of the primaryVolDesc (tag identifier 1) at position 0 of the main volume descriptor sequence (tag, bytes 0-15) = le16 1; descVersion of the primaryVolDesc (tag identifier 1) at position 0 of the reserve volume descriptor sequence (tag, bytes 0-15) = le16 1. The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. A reader that does not check it takes a primary volume descriptor of tag version 1.
