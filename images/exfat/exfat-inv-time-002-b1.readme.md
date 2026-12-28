# exfat-inv-time-002-b1

**Facts** (generated from the build log and the tally): a 16 MiB image.

This does not hold here: Every timestamp is a real date and time (Month 1..12, Day 1 to the last day of the month, Hour 0..23, Minute 0..59, DoubleSeconds 0..29). What a careless reader does with it: takes month 0 as an index into a table of months, or fails on it, and so loses every file that FatFs wrote.
