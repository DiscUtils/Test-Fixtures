# lvm-grd-snapshot-022

**Facts** (generated from the build log and the tally): a 64 MiB image.

Does not check that the chunk lies in the store: the first chunk of the snapshot comes out as what stands behind the store on the disk, or as zeros. The driver fails the read.
