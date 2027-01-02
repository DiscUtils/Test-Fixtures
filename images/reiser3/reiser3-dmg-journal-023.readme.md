# reiser3-dmg-journal-023

**Facts** (generated from the build log and the tally): a 128 MiB image.

The journal header block of a crashed volume is zeros, and the log has gone round once, so the oldest waiting transaction lies behind newer ones. A reader that, without a usable journal header, replays from the first transaction in the log instead of searching for the oldest by number, misses changes; its user sees old names and data as if they were current.
