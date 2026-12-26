# lvm-inv-cache-072-1

**Facts** (generated from the build log and the tally): a 128 MiB image.

The text puts the metadata over the end of the data range, where unused cache blocks hold an older copy that does not have origin block 1 yet. Takes the metadata from the start of the cache volume, as lvm2 always puts it: block 1 comes from the cache and not from the origin.
