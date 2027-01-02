# reiser3-val-log-done

**Facts** (generated from the build log and the tally): a 6 MiB image.

A cleanly unmounted volume whose log is full of old transactions, some of them for blocks that hold file data now. A reader that replays every well-formed transaction, also those the journal header marks as done, puts old blocks back; its user sees deleted names and old data on a clean volume.
