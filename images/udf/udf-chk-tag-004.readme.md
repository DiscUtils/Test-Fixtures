# udf-chk-tag-004

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

UDF-CHK-TAG-004 (tagChecksum of the primaryVolDesc (tag identifier 1) at position 0 of the main volume descriptor sequence (tag, bytes 0-15) = (stored tagChecksum + 1) mod 256.): tagChecksum of the primaryVolDesc (tag identifier 1) at position 0 of the main volume descriptor sequence (tag, bytes 0-15) = (stored tagChecksum + 1) mod 256. The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. A reader that does not check it uses the main sequence although the checksum of its first tag is wrong, and shows the volume `Other` with the file `other`.
