# exfat-inv-time-002-b0

**Facts** (generated from the build log and the tally): a 16 MiB image.

This does not hold here: Every timestamp is a real date and time (Month 1..12, Day 1 to the last day of the month, Hour 0..23, Minute 0..59, DoubleSeconds 0..29). What a careless reader does with it: builds a strict date from 30 February, so that an exception fails the whole listing or the file's stat.
