# lvm-inv-mda-014

**Facts** (generated from the build log and the tally): a 64 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. LVM-INV-MDA-014: raw_locn slot 0 of mda header 0 of PV P: checksum = le32:<stored value xor 0x1>; mda_header 0 of PV P: checksum_xl = le32:<crc32 (INITIAL_CRC) of mda_header bytes 4..511 after the edits>. The mistake it shows: Takes the text although its checksum is another: in it lv0 and lv1 have each other's extents. The disk has one area with one text, so there is no other to fall back on. The driver shows nothing. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

Takes the text although its checksum is another: in it lv0 and lv1 have each other's extents. The disk has one area with one text, so there is no other to fall back on. The driver shows nothing.
