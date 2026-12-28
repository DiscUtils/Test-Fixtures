# exfat-inv-guid-002-b0

**Facts** (generated from the build log and the tally): a 16 MiB image.

This does not hold here: SetChecksum of an in-use Volume GUID entry is the checksum of its set, every byte except bytes 2 and 3 of the entry. What a careless reader does with it: does not verify the entry's checksum and reports {6B29FC41-CA47-1067-B31D-00DD010662DA}, an identity the volume never had; or verifies it and refuses the whole volume, where the files are all readable.
