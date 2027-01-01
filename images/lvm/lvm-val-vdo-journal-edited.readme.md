# lvm-val-vdo-journal-edited

**Facts** (generated from the build log and the tally): a 16 GiB image.

Volumes after a crash, whose newest blocks are only in the recovery journal. The journal ends at the first hole or torn sector, and what lies behind that doesn't count. The rebuild of a volume in state 4 leaves out only the block or sector that is bad and applies what follows.
