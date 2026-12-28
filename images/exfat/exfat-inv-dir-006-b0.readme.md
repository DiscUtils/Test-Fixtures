# exfat-inv-dir-006-b0

**Facts** (generated from the build log and the tally): a 16 MiB image.

This does not hold here: Every entry after the first 00h entry of a directory is also a 00h entry. What a careless reader does with it: continues past the marker and lists a ghost file (/b.bin).
