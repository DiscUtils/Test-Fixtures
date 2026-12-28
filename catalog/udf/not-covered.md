# UDF: cases and invariants no fixture holds

Every live case and invariant without an image of its own, with the reason. A person reviews this list (corpus-build, "Done means").

## Cases

Every live case has a fixture.


Held in part:
- The routes of the NetBSD writers are not taken; where a record has another route, that one is.

## Invariants

Second breaks that fail as the first of the same rule does are listed in `break-plan.tsv` with their reasons.

## Closed gaps of the blind review

- EA-os2-attribute-records: only OS/2 wrote these attributes, under UDF 1.02 to 1.50; none of the readers at hand (Linux, NetBSD, udftools) reads their bodies.
- EA-mac-finder-byte-order: no program at hand reads the Macintosh Finder or volume information fields, so no file, name, time or label differs.
- NAME-embedded-nul: UDF-NAME-005 already holds the name a, U+0000, c (on udf-2k-adshort-objects-edit), which a reader that ends names at a zero shows cut short.
- META-beyond-4-gib: an entry's block number must lie inside the partition's length (Linux refuses it otherwise), so a metadata block whose byte offset reaches 2^32 needs a partition of more than 4 GiB, a large disk of its own for one 32-bit multiplication, which udf-2k-data-past-2t already shows on a plain partition
