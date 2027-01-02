# reiser3-val-power-cut

**Facts** (generated from the build log and the tally): a 12 MiB image.

A volume that lost its power and was mounted once read-only since: it says that it was not unmounted, and a file cut short just before still has its old bytes behind the end. A reader that takes the used part of the last block from the pointer count or from ih_free_space instead of from the size returns the rest of the block too; its user sees extra bytes at the end.
