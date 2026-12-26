# UDF: cases and invariants no fixture holds

Every live case and invariant without an image of its own, with the reason. A person reviews this list (corpus-build, "Done means").

## Cases

- UDF-AD-072: needs two kernels one after the other, which a design cannot name.
- UDF-FE-010: Linux shows a named entry of tag 263 with the type and times that its memory held before, so no view can be recorded. The form without a name is the table of every `udf-2k-unalloctable` volume.
- UDF-FID-270: needs wrudf 1.3, which asks on a terminal; the build has no step for it.
- UDF-MISC-195: needs cdrwtool and a drive that answers packet commands.
- UDF-VAT-009: only NetBSD's makefs puts files on such a volume; the table of mkudffs has two entries, in order.
- UDF-VAT-012: a disk image does not hold which block a drive calls its last recorded one; without that it is the common form.

Held in part:
- UDF-FID-270, -MISC-195, -VAT-009 above have no image of their own, but the form stands in others (`checklist.tsv`); what is missing is the named writer.
- UDF-FE-005: the file of 2^63 bytes is left out.
- The routes of the NetBSD writers are not taken; where a record has another route, that one is.

## Invariants

Second breaks that fail as the first of the same rule does are listed in `break-plan.tsv` with their reasons.

## Closed gaps of the blind review

- EA-os2-attribute-records: only OS/2 wrote these attributes, under UDF 1.02 to 1.50; none of the readers at hand (Linux, NetBSD, udftools) reads their bodies.
- EA-mac-finder-byte-order: no program at hand reads the Macintosh Finder or volume information fields, so no file, name, time or label differs.
- NAME-embedded-nul: UDF-NAME-005 already holds the name a, U+0000, c (on udf-2k-adshort-objects-edit), which a reader that ends names at a zero shows cut short.
- META-beyond-4-gib: an entry's block number must lie inside the partition's length (Linux refuses it otherwise), so a metadata block whose byte offset reaches 2^32 needs a partition of more than 4 GiB, a large disk of its own for one 32-bit multiplication, which udf-2k-data-past-2t already shows on a plain partition
