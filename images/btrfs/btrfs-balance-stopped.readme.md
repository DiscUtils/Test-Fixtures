# btrfs-balance-stopped

**Facts** (generated from the build log and the tally): a 512 MiB image.

A balance that a crash stopped while it moved tree blocks: its relocation trees are still there. What a careless reader does with it: Lists the relocation trees as subvolumes, or reads one of them for its subvolume: older or doubled files. Right: `changed` of 100 bytes, no `gone`, an empty `new`.
