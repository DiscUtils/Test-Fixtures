# iso9660-val-dir-026

**Facts** (generated from the build log and the tally): an image.

A writer that builds its folder blocks in a buffer it does not clear leaves old bytes behind the last record. A record length of 0 ends the block, so nobody has to look at them. The disc is for readers that go on behind that mark and list a file that is no longer there.
