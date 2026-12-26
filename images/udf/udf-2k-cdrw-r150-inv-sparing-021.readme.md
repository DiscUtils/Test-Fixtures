# udf-2k-cdrw-r150-inv-sparing-021

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 1.50 (minimum read 1.50, minimum write 1.50, maximum write 2.01) with 2048-byte blocks; partition maps sparable; a free space bitmap.

Break of UDF-INV-SPARING-021 (In every sparing entry that is in use, origLocation is a packet-aligned block number inside the sparable partition): origLocation of the sparingEntry 0 of the sparing table 0, from the sparing entries of that table = le32: 33 (not a multiple of packetLength 32; choice); origLocation of the sparingEntry 0 of the sparing table 1, from the sparing entries of that table = le32: 33 (not a multiple of packetLength 32; choice). The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. Readers differ here, and the manifest's `expect` holds the one right answer. One kind of reader moves the packet that the entry's block lies in.
