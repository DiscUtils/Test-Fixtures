# iso9660-dmg-session-008

**Facts** (generated from the build log and the tally): an image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. ISO9660-DMG-SESSION-008: fill 1016 00 2048. The mistake it shows: Silently lists an earlier session as if it were the whole disc, or reads on past the end, instead of reporting an error.

This does not hold here: The last session of a disc has a volume descriptor sequence, with its primary volume descriptor, beginning at the 16th logical sector from the start of that session.
