# iso9660-volume-partitions

**Facts** (generated from the build log and the tally): an image.

A disc for a USB stick: a partition table in the system area, and a second descriptor set and tree at the start of its partition. What a careless reader does with it: Follows the partition table and takes the tree of the partition's own descriptors, whose addresses are 16 blocks less, from the start of the disc: B.DAT then has bytes of A.DAT, which lies before it. Or refuses the disc for its first sectors not being zero.
