# Kind: version-decide

Produce unit, corpus-version-survey step 5 ("Decide, per change, which writer builds the past form"): one unit per about 8 change
points. Each record is checked in the unit against the writer and reader traces of the older release (corpus-discover step 3b,
traced at that tag). Common rules: corpus-unit, SKILL.md.

## The brief supplies
- the change points of the batch (`.corpus-work/<fs>/version/change-points/out.jsonl`) and their cases in `catalog/<fs>/cases.jsonl`
- the checkpoint findings: `.corpus-work/<fs>/version/<checkpoint>/notes.md` of the releases covering them
- the writer and reader traces `catalog/<fs>/traces/*.md` (`rg` by symbol, read by heading) and the source trees at the tags
  involved (`$CORPUS_SRC/<name>/<tag>`); releases with no tag are built from a release tarball Phase 2 fetches: say so in `notes`
- the first free ledger ID (`<FS>-V-<NNN>`)

## Method, per change point
Ask these in order and stop at the first answer; check the answer against the traces (an option the latest writer has, a reader
path that accepts the form):
1. Does the change alter bytes on disk? No: close it, no case. `recorded_as: none`, `driver_needed: none`; `notes` says why the
   bytes are the same.
2. Can the latest writer still write the past form through an option? Yes: build with the latest; record the option.
   `latest-tools-option` (a tool option) or `latest-driver` (a driver option). This is worth real effort: an option on current
   tools is far cheaper than an old driver.
3. If not, can the latest reader still read it? Yes: an older writer builds it, the latest can be a second oracle: `older-driver`.
4. If the latest cannot read it, the older writer builds and describes the image: `older-driver`.
5. Does a newer reader change the volume merely by mounting it? Yes: a mixed or migrated case exists; the image from before that
   mount is kept.

One ledger row per change point, ID `<FS>-V-<NNN>`, in the fixed schema (corpus-version-survey, "The ledger schema is fixed"):
`id`, `change_key`, `cases`, `recorded_as` (`none`, `latest-tools-option`, `latest-driver`, `older-driver`), `driver_needed`
(`latest`, `none`, or the older writer's release/era), `migration` (`none`, `on-mount`, `on-first-write`, `explicit: <command>`),
`pointers`, `notes`. "Driver" is the format's reference writer. No other fields or values; anything else goes in `notes`. Whether
the latest writer can write or read the past form is Phase 2's observation, not a field.

If the answer changes a case (a live form gets an older-writer route; a past form is not past after all), write the whole changed
case record to `cases-changed.jsonl` and say why in the row's `notes`. Add a mixed, migrated or interrupted-migration case only
when question 5 says it applies, as a stub in `stubs.jsonl` (`{"id": "S-<unit>-<n>", "feature", "area", "kind": "case", "scenario", "anchors", "pointers", "mistake"}`; `S-<unit>-<n>`
is provisional, numbered by the orchestrator with `number-stubs.py`).

## Output
`out.jsonl` (ledger rows, sorted by id), `cases-changed.jsonl`, `stubs.jsonl`, `log.md` (the question each row stopped at).

## Gates
`lint-catalog.py <out> --kind ledger --catalog <the run's temporary catalog>` and `check-citations.py <out> --sources
catalog/<fs>/sources.json`.

## Summary-line counts
rows by `recorded_as`, cases changed, stubs.
