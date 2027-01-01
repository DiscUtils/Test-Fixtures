# lvm-dmg-raid-048

**Facts** (generated from the build log and the tally): a 200 MiB image.

The image of its own for LVM-DMG-RAID-048, kept apart from the shared image that held it before, so that a reader that fails it shows nothing about other cases. The case: degraded raid6 with two images missing: four recovery forms, data+data (raid6_recov_2data), data+P and data+Q (raid6_recov_datap / plain P/Q rebuild), P+Q (regenerate); kernel tests every pair for up to 64 buffers.
