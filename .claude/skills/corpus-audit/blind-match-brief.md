# Match a blind list of needs against the {fs} catalog

`{needs}` lists what a reader of {fs} must handle, written by people who never saw the catalog. For each line, decide whether the catalog
tests it. Search `{index}` (one line per live record) for the fields, constants and words of the need, open the view of each record that may
hold it (`{view}/<ID>.json`), and compare the form, not the words.

Write one line per need to `match.tsv` in `{folder}`: `<number of the need>\t<verdict>\t<record IDs>\t<reason, one sentence>`. Verdicts:

- `held`: a record has this form, and a program with this mistake fails its test. Name the record, and only one you opened.
- `partly`: a record is near, but its disk would not catch the mistake. Say what is missing.
- `absent`: no record. Name the searches you made (at least three different ones).
- `ruled-out`: `rules.md`, `pruned.tsv` or `not-covered.md` leaves it out on purpose. Name the line.
- `not-a-need`: the source does not say what the need claims, or no reader could show a difference. Say why.

When you hesitate between `held` and `partly`, write `partly`: someone else decides. End with an empty `DONE` file; reply with the count per verdict.
