# lvm-inv-cache-013-1

**Facts** (generated from the build log and the tally): a 128 MiB image.

Goes on although the array block says that it is block 0: the beginning of the volume is wrong, since the metadata also has two of its blocks in each other's place. That swap was planted; the broken field does not cause it. The driver refuses the volume.
