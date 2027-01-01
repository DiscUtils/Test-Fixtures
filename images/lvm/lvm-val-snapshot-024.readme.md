# lvm-val-snapshot-024

**Facts** (generated from the build log and the tally): a 64 MiB image.

Goes by the text's chunk size of 4 KiB and not by the store's of 2 MiB: it finds the exceptions, and old bytes of the origin come out. The driver looks for them 2 MiB into the store and finds none.
