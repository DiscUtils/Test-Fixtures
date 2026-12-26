# lvm-inv-seg-005

**Facts** (generated from the build log and the tally): a 64 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. LVM-INV-SEG-005: lvm2_text_metadata of VG vg: logical_volumes/lv0/segment1/stripes = stripes = [ "pv0", 0, "pv1", 0 ] -> stripes = [ "pv0", 0 ]. The mistake it shows: Counts the stripes in the list and not by stripe_count: lv0 is read from the one disk that is left, so every second 64 KiB are another stripe's. The driver refuses the group. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

Counts the stripes in the list and not by stripe_count: lv0 is read from the one disk that is left, so every second 64 KiB are another stripe's. The driver refuses the group.
