# lvm-inv-mda-007

**Facts** (generated from the build log and the tally): a 100 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. LVM-INV-MDA-007: disk_locn 0 of the mda list of the pv_header of PV P: offset = le64:104857600 (the device size: the header would start at the device end); label_header of PV P: crc_xl = le32:<crc32 over offset_xl .. end of the label sector after the edit>. The mistake it shows: Does not follow the label to the metadata area. It takes the old header at byte 4096 and shows vg/lv0, or takes the failed read past the end for an empty area and shows an unused disk without a report. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

Looks for a metadata area past the end of the disk, where the label puts it. The driver finds no text and shows no volume.
