# Kind: version-read

Produce unit, corpus-version-survey step 4 ("Read each checkpoint for the identified changes"): one unit per checkpoint release.
Common rules: corpus-unit, SKILL.md.

## The brief supplies
- the checkpoint release and its source at that tag (`$CORPUS_SRC/<name>/<tag>`, fetched by `fetch-sources.sh --fs <fs> --tag
  <tag>`; a tarball release the orchestrator fetched), or the documentation for that version
- the change points this release covers (in `.corpus-work/<fs>/version/change-points/out.jsonl`, keyed by what changed) and their
  cases in `catalog/<fs>/cases.jsonl`; "none" for the cut-off release (do the anchor diff only)
- the first free ID number per feature for your past-form cases (the orchestrator gives each checkpoint unit its own range)
- the output folder and gates if different from the step's

Read by heading: corpus-version-survey "Collect the change points" and step 4; record-format sections 2 and 9.

## Method
- Find code by symbol, not by today's file names. For each change point, confirm at this tag what the older form was.
- Write each past form as a case (record-format section 2): a form no writer produces at its latest release. `build` names the
  older writer and an era (`older:<writer> <release>`, plus `format-version:<v>` for a format with versions), `superseded_by` names
  the current case, pointers go into this tag (`<source>:<path>:<line>@<tag> <symbol>`). The record's `id` is final (the lint gate
  accepts no placeholder): the brief names the first free number of each feature for this unit, disjoint from the other checkpoint
  units', and you number from there.
- A form the latest writer still writes, however deprecated, is live: no case. Name the older-writer route for the existing case
  in `notes.md`.
- A feature that is merely new is not a change point: do not write a case for it being absent.
- Run the anchor extractors at this tag (`--at-tag <tag>`, output into `tmp/`) and diff each against today's list in
  `.corpus-work/<fs>/lists/` by `key`. An item that differs and has no case becomes a stub in `stubs.jsonl` (`{"id": "S-<unit>-<n>", "feature", "area", "kind": "case", "scenario": "... (past form: <tag>)", "anchors", "pointers", "mistake"}`; `S-<unit>-<n>`
  is provisional: the orchestrator numbers the stubs with `number-stubs.py`). An extractor that fails on an input that exists in
  another form at the tag is reported, never read as "absent"; "not present at <tag>" rows are not failures.
- A source that was not fetched or is not at the tag: name it in the summary.

## Output
`out.jsonl` (past-form case records, sorted by id; empty if none), `stubs.jsonl`, `notes.md` (per change point: what you found
with pointers; the anchor diff counts; extractor failures).

## Gates
`lint-catalog.py <out> --kind cases --catalog <the run's temporary catalog>` and `check-citations.py <out> --sources
catalog/<fs>/sources.json`. Fix what they report.

## Summary-line counts
past-form cases, stubs, change points confirmed, change points not confirmed at this tag, anchor items differing.
