# lvm-dmg-mirror-012

**Facts** (generated from the build log and the tally): a 100 MiB image.

The image of its own for LVM-DMG-MIRROR-012, kept apart from the shared image that held it before, so that a reader that fails it shows nothing about other cases. The case: mirror with a missing PV under one image (partial VG): the surviving image is read ; also: mirror with a failed image (PV missing) and handle_errors in the dm table.
