# lvm-inv-cache-012

**Facts** (generated from the build log and the tally): a 128 MiB image.

Goes on although an array block says that it holds 510 entries, one more than fit: the beginning of the volume is wrong, since the metadata also has two of its blocks in each other's place. That swap was planted; the broken field does not cause it. The driver refuses the volume.
