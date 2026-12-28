# btrfs-inv-dev-004-b0

**Facts** (generated from the build log and the tally): a 256 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. BTRFS-INV-DEV-004: super dev_item.fsid@283 0f1e2d3c4b5a69788796a5b4c3d2e1f0. The mistake it shows: Takes a device of another file system into the set and lists the files. Right: refused.

This does not hold here: The super block's dev_item.fsid equals the filesystem's metadata UUID (metadata_uuid with METADATA_UUID, else fsid). What a careless reader does with it: Takes a device of another file system into the set and lists the files. Right: refused.
