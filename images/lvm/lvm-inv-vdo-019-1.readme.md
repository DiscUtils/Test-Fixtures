# lvm-inv-vdo-019-1

**Facts** (generated from the build log and the tally): a 4 GiB image.

Takes a page of the block map's tree that says it is another block: a part of the volume reads as another part. The driver warns, takes the page for one that nobody wrote, and gives zeros for that part.
