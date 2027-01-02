# reiser3-dmg-super-011

**Facts** (generated from the build log and the tally): a 64 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. REISER3-DMG-SUPER-011: super @0 zero:512. The mistake it shows: A reader that searches the volume for a magic after the superblock was lost takes an old copy in the log for the real one; its user sees an old or broken state without a word.

The first sector of the superblock at byte 65536 is zeros, while the log still holds older copies of the superblock. A reader that searches the volume for a magic after the superblock was lost takes an old copy in the log for the real one; its user sees an old or broken state without a word.
