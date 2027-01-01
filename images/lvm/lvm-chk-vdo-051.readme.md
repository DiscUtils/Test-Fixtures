# lvm-chk-vdo-051

**Facts** (generated from the build log and the tally): a 4 GiB image.

Does not check the super block's checksum, and takes the number of recoveries in it: with that no block of the recovery journal is valid, and the first 4 MiB are older. The driver refuses the volume.
