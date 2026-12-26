# lvm-refused-writecache

**Facts** (generated from the build log and the tally): a 300 MiB image.

Settings that lvm2 writes and the kernel then rejects, among them a cachevol with no room for a block. The origin's data is whole, but the driver does not load the volume.
