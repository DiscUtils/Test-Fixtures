# lvm-inv-vdo-001

**Facts** (generated from the build log and the tally): a 4 GiB image.

Does not check the geometry block's checksum, and looks for the super block where the changed field says: there lies one of another recovery, for which the recovery journal holds nothing, and the first 4 MiB are older. The driver refuses the volume.
