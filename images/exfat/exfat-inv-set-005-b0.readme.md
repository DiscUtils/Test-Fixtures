# exfat-inv-set-005-b0

**Facts** (generated from the build log and the tally): a 16 MiB image.

This does not hold here: Every secondary entry counted by the SecondaryCount of an in-use File entry has InUse set. What a careless reader does with it: ignores the InUse bit of secondaries and returns /a.bin under the stale name.
