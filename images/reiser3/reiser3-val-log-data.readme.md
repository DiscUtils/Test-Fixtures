# reiser3-val-log-data

**Facts** (generated from the build log and the tally): a 64 MiB image.

File data that is in the log only: a file written again in its place, and a new one. A reader that applies the log only to tree blocks returns old or zero content for files written with data=journal; its user sees wrong file data under right names and sizes.
