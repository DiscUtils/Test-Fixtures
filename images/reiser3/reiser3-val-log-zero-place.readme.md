# reiser3-val-log-zero-place

**Facts** (generated from the build log and the tally): a 64 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. REISER3-VAL-JOURNAL-006: reiser3:log.outside & reiser3:log.zero_place & reiser3:log.waiting>=1. The mistake it shows: A reader that calls a log external only when the device number is not 0 reads block 0 of the main volume as the log; its user sees a refusal or the state before the last changes.

A log on a second disk, whose place in the superblock is device 0 and block 0, as mkreiserfs writes it for plain files. A reader that calls a log external only when the device number is not 0 reads block 0 of the main volume as the log; its user sees a refusal or the state before the last changes.
