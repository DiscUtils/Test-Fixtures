# udf-2k-cdrw-r150-inv-sparing-014-b1

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 1.50 (minimum read 1.50, minimum write 1.50, maximum write 1.50) with 2048-byte blocks; partition maps sparable; a free space bitmap.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. UDF-INV-SPARING-014: mappedLocation of the sparingEntry of entry 0 of the sparing table 0 = number of sectors of the image (the first sector past the end). The mistake it shows: passes over an entry that leads out of the sparing space, reads the packet's old place and shows an older folder.

Break of UDF-INV-SPARING-014 (The mappedLocation of every sparing entry lies in the sparing space inside the medium): mappedLocation of the sparingEntry of entry 0 of the sparing table 0 = number of sectors of the image (the first sector past the end). The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. A reader that does not check it passes over an entry that leads out of the sparing space, reads the packet's old place and shows an older folder.
