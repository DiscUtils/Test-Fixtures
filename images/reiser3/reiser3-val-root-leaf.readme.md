# reiser3-val-root-leaf

**Facts** (generated from the build log and the tally): a 12 MiB image.

A volume of a few files, whose tree is one leaf. A reader that always takes the root block for an internal node reads item heads as keys and child pointers; its user sees an empty volume or an error on a small, sound one.
