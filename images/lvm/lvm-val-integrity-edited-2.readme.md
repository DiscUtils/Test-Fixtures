# lvm-val-integrity-edited-2

**Facts** (generated from the build log and the tally): a 600 MiB image.

The newest blocks of some legs are in the journal only, and one leg does not match its tags. A reader that takes the data area as it is returns older blocks. One journal copy is damaged on one leg, which Linux then drops, and two recalculating volumes have sectors whose tags are wrong or zero above the recalculated position, which is 0 in one of them.
