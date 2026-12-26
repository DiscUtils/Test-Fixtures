# lvm-inv-raid-049

**Facts** (generated from the build log and the tally): a 32 MiB image.

Orders the images by the text, or by the swapped positions in their superblocks, and does not notice that the two differ: the volume is read, by the positions with its chunks in the wrong order and parity among them. The driver refuses the set.
