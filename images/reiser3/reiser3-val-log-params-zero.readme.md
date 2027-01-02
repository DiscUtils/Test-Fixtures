# reiser3-val-log-params-zero

**Facts** (generated from the build log and the tally): an image.

A log without parameters, as mkreiserfs 3.x.0j made them, with transactions to replay. A reader that takes the largest transaction length, or place and size of the log, from the journal header finds zeros on volumes of old mkreiserfs and rejects every transaction; its user sees the state before the last changes.
