# lvm-inv-label-008

**Facts** (generated from the build log and the tally): a 100 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. LVM-INV-LABEL-008: label_header of PV P: offset_xl = le32:473. The mistake it shows: Takes a label whose header says that the rest starts at byte 473, and reads it on into the next sector, where a whole header stands: vg/lv0 is read. The driver refuses the disk. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

Takes a label whose header says that the rest starts at byte 473: the volume is read. The driver refuses it.
