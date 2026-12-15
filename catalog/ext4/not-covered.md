# ext4: cases and invariants no fixture holds

Every case and invariant of `checklist.tsv` that is not held in a fixture (its `contained` column `-`) is listed here with the
reason, the source line it rests on and what was tried. A person reviews this list (corpus-build, "Done means").

## Cases

Every case is held in a fixture: the v2.6.28 forms through the initramfs route (`ext4-4k-kernel-2-6-28`,
`ext4-4k-kernel-2-6-28-journal`), EXT4-VERITY-010 in the arm64 guest with 64 KiB pages (`ext4-16k-verity-64k-pages`).

## Invariants

Each invariant break is its own fixture (`ext4-<bs>-inv-<area>-<nnn>`): a parent design with its case tags removed, plus
host-step debugfs edits (`.corpus-work/skills-edit17/brk.py`). EXT4-INV-LAYOUT-025 is formed by the format itself, with the
patched writer `e2fsprogs 1.47.4-gdtspill` (`ext4-1k-inv-layout-025`). Every break has a fixture.

Built with a rule that cannot see the break: the checklist counts these as `claimed`, though the build's aimed check reports the
rule not held.
- EXT4-INV-SUPERBLOCK-002: dumpe2fs refuses a revision above 1 ("Filesystem revision too high"), so the tally reads nothing.
- EXT4-INV-CRYPT-011: no tool reports `s_encryption_level`, so `ext4:sb.encryption_level` is never a fact.
