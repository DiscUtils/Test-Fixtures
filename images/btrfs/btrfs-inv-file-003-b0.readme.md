# btrfs-inv-file-003-b0

**Facts** (generated from the build log and the tally): a 128 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. BTRFS-INV-FILE-003: replace (259, 108, 0) of tree 5 from extent at 0 of path /r @0:52. The mistake it shows: Reads 53 bytes from an item of 52, the last one out of another item, and follows an address that is not the file's: f shows the bytes of r. Right: refused.

This does not hold here: An EXTENT_DATA item is at least 21 bytes long, and a regular or preallocated one is exactly 53. What a careless reader does with it: Reads 53 bytes from an item of 52: each field lies one byte off, and f comes from a wrong address. Right: refused.
