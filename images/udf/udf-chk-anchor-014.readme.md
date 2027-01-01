# udf-chk-anchor-014

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

UDF-CHK-ANCHOR-014 (the whole descriptor of the anchorVolDescPtr at the sector 256 of the volume = the primary volume descriptor of the main sequence (tagIdent 1), with tagLocation 256 and its tagChecksum computed anew.): the whole descriptor of the anchorVolDescPtr at the sector 256 of the volume = the primary volume descriptor of the main sequence (tagIdent 1), with tagLocation 256 and its tagChecksum computed anew. The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. A reader that does not check it takes the sound descriptor at 256 for an anchor, although it is the primary volume descriptor, and finds no volume.
