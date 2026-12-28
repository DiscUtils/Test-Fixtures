# ISO 9660: cases and breaks no fixture holds

Every live case and rule is held in a fixture. This page lists what is not on any image besides, and what no wrong reader proves. A person reviews it (corpus-build, "Done means").

## Cases and rules

None is missing.

## Second values without an image

Another image shows the same mistake; [pruned.tsv](pruned.tsv) has a line for each break of a rule that was not built. Of the cases:

- ISO9660-RRRELOC-004 has two layouts: `rr_moved` and the root. A relocation directory named RELOC is the same mistake.
- ISO9660-SUSP-019 has two of the builds that were planned; the third was the same mistake.

## Held, but not from the writer that the record names

- ISO9660-SUSP-017: field edits. mkisofs `-apple` needs a character table that the pinned build has not; the bytes are those of its source.
- ISO9660-FILE-015: small files joined by an edit, with the bytes that the writer's source gives.
- Forms that only an old release wrote (`older:` in the record): field edits of a current image.
- What departs from its record in a command or a value is in [departures.tsv](departures.tsv).

## Held, but no document or program settles the answer

The field is not compared, or the object has only the strict answer ([expect.tsv](expect.tsv)).

- Only an error is right: ISO9660-INV-SUSP-013, ISO9660-INV-ELTORITO-008, ISO9660-INV-XAR-001, ISO9660-INV-RRATTR-003, ISO9660-INV-FILE-004, ISO9660-INV-ZISOFS-002.
- The date is not compared: ISO9660-XAR-004, ISO9660-RRATTR-017, ISO9660-RRATTR-018, ISO9660-FILE-016 (its second file), ISO9660-INV-TIME-001, ISO9660-INV-RRATTR-006, ISO9660-INV-RRATTR-007.

## Held, but no wrong reader proves it

[proof-kinds.tsv](proof-kinds.tsv) has each image, case, mistake and kind. Other than `other data` and `too strict`:

- `silent`: the wrong reader leaves something out or gives nothing: ISO9660-DIR-002, ISO9660-DIR-003, ISO9660-DIR-005, ISO9660-DIR-008, ISO9660-DIR-010, ISO9660-ELTORITO-012, ISO9660-ELTORITO-013, ISO9660-ELTORITO-019, ISO9660-ELTORITO-023, ISO9660-ELTORITO-027, ISO9660-FILE-003, ISO9660-FILE-004, ISO9660-FILE-007, ISO9660-FILE-011, ISO9660-FILE-012, ISO9660-FILE-014, ISO9660-INV-DIR-001, ISO9660-INV-DIR-004, ISO9660-INV-DIR-007, ISO9660-INV-DIR-009, ISO9660-INV-DIR-010, ISO9660-INV-DIR-011, ISO9660-INV-DIR-013, ISO9660-INV-DIR-015, ISO9660-INV-DIR-016, ISO9660-INV-DIR-017, ISO9660-INV-DIR-018, ISO9660-INV-FILE-001, ISO9660-INV-FLAGS-002, ISO9660-INV-INTERLEAVE-002, ISO9660-INV-PATHTABLE-005, ISO9660-INV-RRATTR-003, ISO9660-INV-RRATTR-007, ISO9660-INV-RRATTR-010, ISO9660-INV-RRRELOC-002, ISO9660-INV-RRRELOC-003, ISO9660-INV-RRRELOC-004, ISO9660-INV-TIME-001, ISO9660-INV-VD-004, ISO9660-INV-VD-007, ISO9660-INV-VD-008, ISO9660-NAME-012, ISO9660-NAME-014, ISO9660-PATHTABLE-001, ISO9660-PATHTABLE-002, ISO9660-RRRELOC-005, ISO9660-RRRELOC-007, ISO9660-ZISOFS-007.
- `does not end`: ISO9660-DIR-011, ISO9660-INV-DIR-008, ISO9660-INV-JNAME-006, ISO9660-INV-NAME-003, ISO9660-INV-PATHTABLE-004, ISO9660-INV-RRRELOC-001, ISO9660-INV-SESSION-002, ISO9660-INV-SUSP-007, ISO9660-INV-VD-001.
- `no sibling`: every disc has the form, so the mistake fails on ordinary discs as well: ISO9660-DIR-001, ISO9660-TIME-006, ISO9660-VD-001.
- Proven on another of its images, and silent or endless on one: ISO9660-INV-FILE-003, ISO9660-INV-PATHTABLE-003, ISO9660-INV-RRATTR-011, ISO9660-INV-SUSP-009, ISO9660-INV-ZISOFS-003, ISO9660-RRRELOC-004.
- ISO9660-INV-PATHTABLE-006: its wrong reader does not find a folder and refuses, and a strict reader refuses the disc too, so no test can tell them apart (`choice`).
