# lvm-val-vdo-crashed

**Facts** (generated from the build log and the tally): a 16 GiB image.

The block map on disk is older than the journal here. A reader that does not apply the journal returns zeros or older data for the newest writes.
