# exfat-inv-name-005-b1

**Facts** (generated from the build log and the tally): a 16 MiB image.

This does not hold here: A name holds, within its NameLength characters, no control code (0001h-001Fh) and none of " * / : < > ? \ | (specification 7.7.3, table 35). What a careless reader does with it: takes the backslash for a path separator, or refuses the name for its character, and loses the file.
