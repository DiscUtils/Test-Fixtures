# lvm-inv-seg-007

**Facts** (generated from the build log and the tally): a 64 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. LVM-INV-SEG-007: lvm2_text_metadata of VG vg: logical_volumes/lv1/segment1/stripes = [ "pv0", 4 ] -> [ "pvX", 4 ]. The mistake it shows: Reads zeros where a segment of lv1 lies on a disk that the text does not list. The disk has one area with one text, so there is no other to fall back on. The driver refuses the group. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

Reads on although a segment of lv1 lies on a disk that the text does not list. The disk has one area with one text, so there is no other to fall back on. The driver refuses the group.
