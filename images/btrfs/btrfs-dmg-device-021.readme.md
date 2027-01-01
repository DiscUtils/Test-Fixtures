# btrfs-dmg-device-021

**Facts** (generated from the build log and the tally): a 160 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. BTRFS-DMG-DEVICE-021: --size 160M. The mistake it shows: Gives zeros for the file whose bytes lay behind the end of the image, without an error.

This does not hold here: A device item's total_bytes is not larger than the size of its device. What a careless reader does with it: Opens an image that was cut short, and fails or returns zeros where its end is missing. Right: refused.
