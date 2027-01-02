# reiser3-val-log-no-commit

**Facts** (generated from the build log and the tally): a 64 MiB image.

A transaction without its commit block among those that wait, as a torn write leaves it. A reader that does not ask for a matching commit block replays a transaction that was never finished, and what follows it; its user sees changes that the file system never completed, such as names that the driver does not show.
