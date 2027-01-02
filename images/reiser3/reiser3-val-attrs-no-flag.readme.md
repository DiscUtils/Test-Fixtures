# reiser3-val-attrs-no-flag

**Facts** (generated from the build log and the tally): a 12 MiB image.

Attribute bits in stat data, and no flag in the superblock that says they were cleared. A reader that shows the attribute word although the superblock does not vouch for it reports leftover bits; its user sees files as immutable or append-only at random.
