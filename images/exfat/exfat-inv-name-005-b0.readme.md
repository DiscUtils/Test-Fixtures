# exfat-inv-name-005-b0

**Facts** (generated from the build log and the tally): a 16 MiB image.

This does not hold here: A name holds, within its NameLength characters, no control code (0001h-001Fh) and none of " * / : < > ? \ | (specification 7.7.3, table 35). What a careless reader does with it: takes the slash in the name for a path separator, joins it into a path and reads or writes in a folder that does not exist, or outside the folder.
