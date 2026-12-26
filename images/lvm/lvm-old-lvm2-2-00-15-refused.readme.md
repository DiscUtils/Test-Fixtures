# lvm-old-lvm2-2-00-15-refused

**Facts** (generated from the build log and the tally): a 100 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. LVM-MIRROR-107: lvm:seg.type=mirror & lvm:lv.status.PVMOVE & !lvm:seg.region_size. The mistake it shows: Shows the volume without the part that the move holds, or with other data. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

A move of extents that lvm2 2.00.15 started and nobody finished. Its mirror segment names no region size. Current lvm2 reads that as zero and refuses the whole group, so the data can only be read by following the text by hand.
