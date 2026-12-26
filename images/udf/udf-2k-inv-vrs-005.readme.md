# udf-2k-inv-vrs-005

**Facts** (generated from the build log and the tally): a 2 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

Break of UDF-INV-VRS-005 (Every volume structure descriptor of the VRS (BEA01, NSR02 or NSR03, and TEA01) has structType 0 (byte 0)): structType of the beginningExtendedAreaDesc of the volume structure descriptor at slot 0 (byte 32768) of the volume recognition sequence = 0x01. The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. Readers differ here, and the manifest's `expect` holds the one right answer. One kind of reader does not find the recognition sequence, as its first structure has another type.
