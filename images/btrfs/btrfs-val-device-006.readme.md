# btrfs-val-device-006

**Facts** (generated from the build log and the tally): a 256 MiB image.

A volume and its copy on a second disk, each written to since. What a careless reader does with it: Joins disks of one fsid into one volume: `second` is shown with `first`, or files are mixed. Right: two volumes of one device each; the first disk's has `first`.
