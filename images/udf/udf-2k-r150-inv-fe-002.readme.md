# udf-2k-r150-inv-fe-002

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 1.50 (minimum read 1.50, minimum write 1.50, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

Break of UDF-INV-FE-002 (A file entry's descriptor tag holds the tagLocation of the block it sits in, a tag checksum equal to the byte sum of tag bytes 0-3 and 5-15 modulo 256, a descVersion of 2 or 3, and a descCRC equal to the CRC-ITU-T of the descCRCLength bytes after the tag): icbTag.reserved of the fileEntry of path /f1 (FE, tag 261) = 0x01. Paths are those of the base in the record; here they lie under `/cases/UDF-INV-FE-002`. The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. A reader that does not check it reads an entry whose checksum over the content is wrong.
