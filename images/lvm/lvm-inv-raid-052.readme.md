# lvm-inv-raid-052

**Facts** (generated from the build log and the tally): a 32 MiB image.

Takes no notice of a reshape in a set with an image to rebuild. The first 2 MiB lie in the new order already, and a reader that passes over the reshape reads them in the old one: chunks in the wrong place. The driver refuses the set.
