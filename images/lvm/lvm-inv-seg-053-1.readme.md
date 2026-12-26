# lvm-inv-seg-053-1

**Facts** (generated from the build log and the tally): a 128 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. LVM-INV-SEG-053: lvm2_text_metadata of VG vg: logical_volumes/<pool>/segment1/metadata_format = metadata_format = 2 -> metadata_format = 1. The mistake it shows: Falls back to the older text, in the second area, because a cache pool has the flag METADATA_FORMAT and a metadata_format of 1: there the volumes a and b have each other's extents. The newest text can be read, so it counts, and the driver refuses the whole group. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

Takes the newest text, in the first area, although a cache pool has the flag METADATA_FORMAT and a metadata_format of 1: there the volumes a and b have each other's extents. The driver takes this text, too, and refuses the whole group.
