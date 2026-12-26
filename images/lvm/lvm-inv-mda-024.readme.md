# lvm-inv-mda-024

**Facts** (generated from the build log and the tally): a 100 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. LVM-INV-MDA-024: lvm2_text_metadata of VG V (text of raw_locn slot 0 of mda header 0): first 16 bytes of the text = 16 bytes of 0xff; raw_locn slot 0 of mda header 0 of PV P: checksum = le32:<crc32 (INITIAL_CRC) of the edited text>; mda_header 0 of PV P: checksum_xl = le32:<crc32 (INITIAL_CRC) of mda_header bytes 4..511 after the edits>. The mistake it shows: Shows a volume although the text begins with 16 bytes of 0xff. The disk has one area with one text, so there is no other to fall back on. The driver shows nothing. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

Shows a volume although the text begins with 16 bytes of 0xff. The disk has one area with one text, so there is no other to fall back on. The driver shows nothing.
