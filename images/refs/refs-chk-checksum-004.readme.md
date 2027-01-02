# refs-chk-checksum-004

**Facts** (generated from the build log and the tally): an image.

The CRC-32C of one cluster of a file made wrong, the pages above made right. It starts from refs-val-base; a reader with the mistake: a reader returns the content without comparing, or zeros for the cluster without a word, and its user never learns of the mismatch.
