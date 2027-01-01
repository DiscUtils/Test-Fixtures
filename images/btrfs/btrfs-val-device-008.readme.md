# btrfs-val-device-008

**Facts** (generated from the build log and the tally): a 256 MiB image.

A volume of two devices whose fsid was changed: its tree blocks and device items keep the old one. What a careless reader does with it: Compares the fsid of the device items or tree blocks with the new one and refuses them, or looks for seeds. Right: they hold metadata_uuid.
