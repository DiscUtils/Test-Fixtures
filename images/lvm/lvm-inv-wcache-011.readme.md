# lvm-inv-wcache-011

**Facts** (generated from the build log and the tally): a 256 MiB image.

Takes the block size of 3000 bytes that the text gives for that of the writecache, and reads its blocks at the wrong places. The driver refuses the volume.
