# reiser3-val-log-wraps

**Facts** (generated from the build log and the tally): a 64 MiB image.

A waiting transaction begins at the end of the log and ends at its start. A reader that does not go on at the start of the log when a transaction reaches its end takes the journal header or file blocks for logged blocks, or drops the transaction; its user sees broken or old content.
