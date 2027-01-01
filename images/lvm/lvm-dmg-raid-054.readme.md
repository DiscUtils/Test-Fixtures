# lvm-dmg-raid-054

**Facts** (generated from the build log and the tally): a 200 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. LVM-DMG-RAID-054: lvm:lv.tail=_rimage__N & lvm:lv.under.raid4. The mistake it shows: Shows the group without one of the renamed images, or the set with other data. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

A raid4 whose takeover stopped between two commits: renamed images without their metadata volumes. lvm2 refuses the text.
