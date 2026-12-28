# btrfs-inv-dev-001-b0

**Facts** (generated from the build log and the tally): a 256 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. BTRFS-INV-DEV-001: chunk of data stripe 0 dev_uuid@64 aa x 16. The mistake it shows: Finds the device by its number alone and lists the files. Right: refused, this device is not there.

This does not hold here: Every chunk stripe's devid and dev_uuid together are those of one device item. What a careless reader does with it: Finds the device by its number alone and lists the files. Right: refused, this device is not there.
