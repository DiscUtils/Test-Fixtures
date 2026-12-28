# SquashFS: cases and invariants no fixture holds

Every live case and invariant without an image of its own, with the reason. A person reviews this list (corpus-build, "Done means").

## Cases

Every live case has an image. Three are proved in the image of another case, which has the same form (the design names both under `shows`).
The cases on the shared disks of [merged.tsv](merged.tsv) have a folder of their own there and are not listed:

- SQUASHFS-FILE-003: squashfs-comp-019
- SQUASHFS-FRAG-028: squashfs-file-012
- SQUASHFS-SB-021: squashfs-dir-026

The cases taken out on 2026-12-27 are in [reduced.tsv](reduced.tsv), with the reason for each.

## Invariants

Every live invariant has an image, one break of it at least.

- SQUASHFS-INV-INODE-001, -002, -003, -004, break 1 of each: the same field as break 0, on the root's inode in place of a file's (`break-order.tsv`: a
  variant). squashfs-inv-volume-026 is the image whose root cannot be loaded.

The breaks that no plausible reader shows are retired or dropped, with the reason in `pruned.tsv`.
