# LVM2: cases and invariants no fixture holds

Every live case without an image of its own, with the reason. A person reviews this list (corpus-build, "Done means").

## Cases

None: every live case has an image.

## Invariants

Every live invariant has an image, and so has each of the 369 breaks that need one. A further break marked `variant` in `break-order.tsv` fails as another one of its rule does and has none.

One valid form of LVM-INV-SEG-024 has no image: a volume named pvmove0 with segment_count = 0, which the rule allows. lvm2 2.03.05 refuses such a group and `lvs -a` of 2.03.44 crashes on it, so there is no reference answer to record.
