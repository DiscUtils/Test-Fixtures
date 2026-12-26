# lvm-inv-thin-014

**Facts** (generated from the build log and the tally): a 64 MiB image.

Takes a mapping leaf without its checksum: the first two blocks of thin1 come out in each other's place. The driver refuses the pool, as thin_check finds the node.
