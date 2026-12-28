# exfat-inv-set-006-b0

**Facts** (generated from the build log and the tally): a 16 MiB image.

This does not hold here: Every in-use secondary entry belongs to the set of an in-use primary entry before it: it is one of the SecondaryCount entries that follow that primary. What a careless reader does with it: keeps the last File entry as current and hangs every C0h and C1h it meets on it, so keep1.txt gets the size, clusters and name characters of the deleted file, or stops at an orphan and loses keep2.txt, or assembles a phantom file.
