# lvm-inv-seg-013

**Facts** (generated from the build log and the tally): a 64 MiB image.

Reads stripes of 8 MiB although each leg has 4 MiB: the first leg is read past its end, or a stripe comes out where another belongs. The driver does not start the volume.
