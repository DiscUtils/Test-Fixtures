# btrfs-raid5-damaged

**Facts** (generated from the build log and the tally): a 256 MiB image.

RAID5 on four devices with bad sectors in two data columns of one full stripe, and a bad tree block. What a careless reader does with it: Never tries the parity of a device that is there, or rebuilds a whole 64 KiB unit from units that have a bad sector of their own: an error or wrong bytes. Right: every file, each sector rebuilt alone.
