# lvm-refused-copies

**Facts** (generated from the build log and the tally): a 100 MiB image.

Disks of one group that disagree. No rule picks a winner that brings the volumes up, and lvm2 leaves them down; a reader that merges the texts shows volumes that don't exist.
