# lvm-inv-integ-001-1

**Facts** (generated from the build log and the tally): a 128 MiB image.

Takes the first leg's metadata, whose magic is empty, for none and reads the leg as it is: its first blocks are the older bytes, as the journal holds the newer ones. The driver does not start that leg, and a read of it fails; one that md sends to the second leg gives the right data. A reader that goes to the second leg for all of it is right, too.
