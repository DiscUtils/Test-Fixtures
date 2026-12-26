# lvm-inv-lv-003

**Facts** (generated from the build log and the tally): a 64 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. LVM-INV-LV-003: lvm2_text_metadata of VG vg: logical_volumes/lv0/segment1/start_extent = start_extent = 0 -> start_extent = 1. The mistake it shows: Puts the segments behind each other without looking at start_extent: lv0 is half as long and begins with the bytes of its second half. The driver refuses the group. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

Puts the segments behind each other without looking at start_extent: lv0 is half as long and begins with the bytes of its second half. The driver refuses the group.
