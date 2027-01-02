# refs-dmg-checkpoint-002

**Facts** (generated from the build log and the tally): an image.

The checkpoint with the higher clock torn: its first 512 bytes stand, with the signature, and the rest is zero; the other one is whole. It starts from refs-val-base; a reader with the mistake: a reader gives up when one of the two checkpoints is bad, or uses the torn one because it has the signature, and its user gets no volume.
