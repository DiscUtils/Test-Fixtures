# exfat-val-bitmap-002

**Facts** (generated from the build log and the tally): a 16 MiB image.

The bitmap is longer than the volume needs, the rest of it set. What a careless reader does with it: requires the exact size and refuses the volume, or counts bits over the whole DataLength and shows a wrong free count.
