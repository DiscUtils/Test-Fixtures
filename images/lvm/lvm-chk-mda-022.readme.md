# lvm-chk-mda-022

**Facts** (generated from the build log and the tally): a 64 MiB image.

The metadata header of the first area has a wrong checksum over a sound text. lvm2 sets that area aside and takes the older text of the second area, in which the names lv0 and lv1 are exchanged. A reader that goes by the first area gives both volumes their own bytes, which is right too.
