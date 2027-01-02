# reiser3-grd-tree-014

**Facts** (generated from the build log and the tally): a 12 MiB image.

The root node was written over its own last child as well, so that the block that should be that leaf holds a copy of the root, whose last pointer names the block itself. A reader that follows child pointers without checking that the level falls goes round for ever when one leads back to its own node or an ancestor; its user sees a hang or a stack overflow.
