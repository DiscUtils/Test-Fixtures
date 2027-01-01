# lvm-chk-thin-044

**Facts** (generated from the build log and the tally): a 64 MiB image.

Goes on although a mapping leaf is marked neither as an internal node nor as a leaf: the beginning of the volume is wrong, since the metadata also has two of its blocks in each other's place. That swap was planted; the broken field does not cause it. The driver refuses the volume.
