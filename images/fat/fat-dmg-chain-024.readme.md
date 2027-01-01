# fat-dmg-chain-024

**Facts** (generated from the build log and the tally): a 40 MiB image.

The first FAT begins with a copy of FSInfo and of the sectors behind it, which mlabel wrote one sector too far. What a careless reader does with it: follows the zero entries of the first FAT copy and shows files short, empty or with wrong bytes, or an empty root, without an error. A right reader refuses the volume, or reads it through the second copy.
