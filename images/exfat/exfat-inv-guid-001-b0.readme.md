# exfat-inv-guid-001-b0

**Facts** (generated from the build log and the tally): a 16 MiB image.

This does not hold here: The VolumeGuid of an in-use Volume GUID entry is not the null GUID. What a careless reader does with it: reports {00000000-0000-0000-0000-000000000000} as the volume's identity instead of no GUID, so this volume and any other with the same fault look like one.
