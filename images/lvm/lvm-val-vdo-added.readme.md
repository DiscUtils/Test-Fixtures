# lvm-val-vdo-added

**Facts** (generated from the build log and the tally): a 8 GiB image.

A volume smaller than its pool's virtual size, and one whose block numbers have an offset, as `lvm_import_vdo` leaves it. The second reads as garbage without the offset.
