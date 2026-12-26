# udf-2k-inv-vrs-001

**Facts** (generated from the build log and the tally): a 2 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. UDF-INV-VRS-001: stdIdent of the volStructDesc of the NSR slot (k=1, byte 34816) of the volume recognition sequence = 5445413031 (TEA01). The mistake it shows: opens the volume but lists names, sizes or contents that differ from the volume before the edit, or opens it as empty. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

Break of UDF-INV-VRS-001 (The volume recognition sequence holds an NSR02 or NSR03 descriptor before any slot whose identifier is none of CD001, BEA01, BOOT2, CDW02, NSR02, NSR03: a TEA01 slot, an unknown identifier or an all-zero slot ends the sequence, so an NSR behind such a slot is not part of it): stdIdent of the volStructDesc of the NSR slot (k=1, byte 34816) of the volume recognition sequence = 5445413031 (TEA01). The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. A reader that does not check it mounts a disk whose recognition sequence names no version of the standard.
