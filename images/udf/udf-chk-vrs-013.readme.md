# udf-chk-vrs-013

**Facts** (generated from the build log and the tally): a 2 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

UDF-CHK-VRS-013 (structVersion of the NSRDesc of the volume structure descriptor at slot 1 (byte 34816) of the volume recognition sequence = 0x00.): structVersion of the NSRDesc of the volume structure descriptor at slot 1 (byte 34816) of the volume recognition sequence = 0x00. The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. Readers differ here, and the manifest's `expect` holds the one right answer. One kind of reader does not find the recognition sequence, as a structure has version 0.
