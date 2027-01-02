# reiser3-val-8gib

**Facts** (generated from the build log and the tally): a 8 GiB image.

A volume of 8 GiB with file blocks beyond the first 4 GiB. A reader that multiplies block number and block size in 32 bits reads the wrong place for everything beyond 4 GiB; its user sees wrong data in files there.
