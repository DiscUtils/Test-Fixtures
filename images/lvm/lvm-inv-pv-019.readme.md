# lvm-inv-pv-019

**Facts** (generated from the build log and the tally): a 64 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. LVM-INV-PV-019: text:vg/logical_volumes/lv1/segment1/stripes: "pv0", 4 => "pv0", 0. The mistake it shows: Leaves one of the two volumes out, as its extents have an owner already, and shows the rest of the group. The driver refuses the group. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

Does not see that two LVs name the same extents: lv1 reads as lv0's bytes. The driver refuses the group.
