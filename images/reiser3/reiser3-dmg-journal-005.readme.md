# reiser3-dmg-journal-005

**Facts** (generated from the build log and the tally): a 64 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. REISER3-DMG-JOURNAL-005: the disk with the log is left out. The mistake it shows: A reader that is given the main volume without its lost log device shows the old state as if it were current; its user is not told that the last changes are missing.

Break of REISER3-DMG-JOURNAL-005: the disk with the log is left out. A reader that is given the main volume without its lost log device shows the old state as if it were current; its user is not told that the last changes are missing.
