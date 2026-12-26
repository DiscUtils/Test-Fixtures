# lvm-inv-seg-029-1

**Facts** (generated from the build log and the tally): a 64 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. LVM-INV-SEG-029: lvm2_text_metadata of VG vg: logical_volumes/lv1/segment1/stripes = [ "pv0", 4 ] -> [ "pv0", 4294967296 ]. The mistake it shows: Keeps the low 32 bits of extent 4294967296, where a segment of lv1 begins: lv1 reads as lv0. The disk has one area with one text, so there is no other to fall back on. The driver refuses the group. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

Reads on although a segment of lv1 begins at extent 4294967296. The disk has one area with one text, so there is no other to fall back on. The driver refuses the group.
