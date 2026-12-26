# lvm-integrity-split

**Facts** (generated from the build log and the tally): a 100 MiB image.

The integrity metadata of each leg lies in two pieces, with another volume between them. The tags cross from one piece to the other, so a reader that takes the metadata volume for one run checks the data against foreign bytes.
