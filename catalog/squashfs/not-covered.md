# SquashFS: cases and invariants no fixture holds

Every live case and invariant without an image of its own, with the reason. A person reviews this list (corpus-build, "Done means").

## Cases

- SQUASHFS-DIRIDX-010, SQUASHFS-DIRIDX-017: not observed. The designs are there and the images were made, but Linux had not walked the folder of 65,535
  names after 30 minutes; a second run, with a limit of two hours, was stopped after 20 minutes. One lookup in it takes 18 to 38 ms.

No image of their own, but the form stands in others (`checklist.tsv`):
- SQUASHFS-INODE-040: written only by squashfs-tools-ng before 0.7.0, which the build does not have; squashfs-inv-inode-002 has the mode's type bits.
- SQUASHFS-XATTR-090: about a kernel built without CONFIG_SQUASHFS_XATTR; every image with attributes has the form.

Proved in the image of another case, which has the same form (the design names both under `shows`). The cases on the shared disks of
[merged.tsv](merged.tsv) have a folder of their own there and are not listed:

- SQUASHFS-COMP-007: squashfs-comp-001, squashfs-comp-002, squashfs-comp-003, squashfs-comp-005
- SQUASHFS-COMP-009: squashfs-comp-008, squashfs-comp-008-v2, squashfs-comp-008-v4
- SQUASHFS-COMP-012: squashfs-comp-008-v3
- SQUASHFS-COMP-013: squashfs-comp-004
- SQUASHFS-COMP-023: squashfs-comp-004
- SQUASHFS-DIRIDX-005: squashfs-diridx-004
- SQUASHFS-DUP-005: squashfs-dup-001
- SQUASHFS-EXPORT-003: squashfs-dir-026
- SQUASHFS-EXPORT-007: squashfs-export-001
- SQUASHFS-FILE-003: squashfs-comp-019
- SQUASHFS-FRAG-039: squashfs-frag-030
- SQUASHFS-INODE-009: squashfs-dir-026
- SQUASHFS-META-005: squashfs-meta-002
- SQUASHFS-SB-002: squashfs-sb-001
- SQUASHFS-SB-011: squashfs-sb-001
- SQUASHFS-SB-021: squashfs-dir-026
- SQUASHFS-SB-027: squashfs-sb-001
- SQUASHFS-SB-028: squashfs-dir-026
- SQUASHFS-SB-036: squashfs-sb-001
- SQUASHFS-SB-042: squashfs-export-004, squashfs-export-005
- SQUASHFS-SB-051: squashfs-sb-025
- SQUASHFS-SB-053: squashfs-sb-010
- SQUASHFS-XATTR-041: squashfs-xattr-034

## Invariants

Every live invariant has an image, one break of it at least.

- SQUASHFS-INV-INODE-001, -002, -003, -004, break 1 of each: the same field as break 0, on the root's inode in place of a file's (`break-order.tsv`: a
  variant). squashfs-inv-volume-026 is the image whose root cannot be loaded.

The breaks that no plausible reader shows are retired or dropped, with the reason in `pruned.tsv`.
