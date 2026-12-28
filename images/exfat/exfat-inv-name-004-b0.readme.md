# exfat-inv-name-004-b0

**Facts** (generated from the build log and the tally): a 16 MiB image.

This does not hold here: None of the first NameLength characters of a name is 0000h. What a careless reader does with it: returns a name with an embedded NUL, or a cut name that collides with another file.
