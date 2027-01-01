# btrfs-dmg-super-017

**Facts** (generated from the build log and the tally): a 128 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. BTRFS-DMG-SUPER-017: super label@299 4c x 256. The mistake it shows: Looks for the end of the label behind its field: 256 letters L and bytes of the next field. Right: refused, as Linux does.

This does not hold here: The label field of the super block (offset 299, 256 bytes) holds a NUL byte, so a label is at most 255 bytes. What a careless reader does with it: Looks for the end of the label behind its field: 256 letters L and bytes of the next field. Right: refused, as Linux does, or a label of 256 L.
