# exfat-inv-label-001-b0

**Facts** (generated from the build log and the tally): a 16 MiB image.

This does not hold here: The first CharacterCount units of the Volume Label hold no 0000h and none of the characters forbidden in file names (0001h-001Fh and " * / : < > ? \ |; specification 7.3.3, table 35). What a careless reader does with it: returns the three units with the NUL inside the name, or validates the label like a file name and refuses the volume.
