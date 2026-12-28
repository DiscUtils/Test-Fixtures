# btrfs-inv-chunk-001-b0

**Facts** (generated from the build log and the tally): a 256 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. BTRFS-INV-CHUNK-001: chunk of data num_stripes@44 u16 0. The mistake it shows: Divides by the number of stripes, or maps the chunk nowhere. Right: the item is refused, and the volume with it.

This does not hold here: A chunk item that is not flagged REMAPPED has num_stripes of at least 1. What a careless reader does with it: Divides by the number of stripes, or maps the chunk nowhere. Right: the item is refused, and the volume with it.
