# lvm-dmg-integrity-021

**Facts** (generated from the build log and the tally): a 600 MiB image.

The image of its own for LVM-DMG-INTEGRITY-021, kept apart from the shared image that held it before, so that a reader that fails it shows nothing about other cases. The case: raid1 LV with integrity on both images: one image's data area holds a flipped byte under a tag written for the old byte, the other image intact.
