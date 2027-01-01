# lvm-val-refused-reshape

**Facts** (generated from the build log and the tally): a 200 MiB image.

A raid5 that lost a stripe, with its freed images still in the text, and one whose reshape stopped between two commits. The kernel loads neither.
