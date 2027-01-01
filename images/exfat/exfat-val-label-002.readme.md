# exfat-val-label-002

**Facts** (generated from the build log and the tally): a 16 MiB image.

A volume GUID entry with other flags and reserved bytes. What a careless reader does with it: requires the flags word and reserved bytes to be zero, or leaves them out of the set checksum, and so reports no volume GUID or refuses the root. exfat-spec section 7.5.4: bits 2-15 are CustomDefined. Linux exposes no volume GUID, so only a reader that reports it can show the first half. relan's mount rejects any A0h entry as an unknown type, whatever these bytes hold (EXFAT-VAL-LABEL-001).
