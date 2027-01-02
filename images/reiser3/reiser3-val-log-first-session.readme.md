# reiser3-val-log-first-session

**Facts** (generated from the build log and the tally): a 64 MiB image.

A volume that lost its power in its first session, so that the journal header says that nothing was ever written home. A reader that takes last flushed transaction 0 in the journal header for nothing to replay, instead of searching the log, misses all that was written since the volume was made; its user sees an empty or old volume.
