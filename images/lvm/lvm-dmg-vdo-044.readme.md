# lvm-dmg-vdo-044

**Facts** (generated from the build log and the tally): a 9 GiB image.

The image of its own for LVM-DMG-VDO-044, kept apart from the shared image that held it before, so that a reader that fails it shows nothing about other cases. The case: Crash in lvextend of an active vdo pool before vg_commit: the super block physical_blocks is larger than the _vdata size in the committed text.
