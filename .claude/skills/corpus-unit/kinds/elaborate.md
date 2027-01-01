# Kind: elaborate (step 5)

One unit writes the records of 10 to 15 judged candidates of one area, each checked against the traces while it is written. The part `xref` is at the end.

**Packet:** your lines (`given.jsonl`: name, class, area, form, sentence, cause or guard or check, anchors, pointers) with list rows and source excerpts; the record format,
sections 1 to 6 and 8; the sections of `rules.md` that the plan names; the trace sections. **Brief supplies:** the area, and a base that another unit changed.

## Write
Keep `id`, `class`, `area` and the form. Fill the fields of the record format. What it does not say:
- **`mistake`** is the judges' sentence; change it only where a trace shows that a reader would show something else, and say so in the summary.
- **`build`**: each option is one that this writer takes in that era; sibling tools have their own. An input that the writer reads (a file list, an xattr) passes the writer's own
  filters. Every value about the image comes from this writer's trace, never from a sibling's rule. For `DMG` the edits leave what the row of `causes.md` says: old bytes old, new
  bytes new.
- **`expected`** comes from its authority. The reader trace shows where a reader stops, not what is right. `still_reads` is worked out from the layout, not assumed.
- What you cannot find is a row in `gaps.tsv` in your folder (`id field note`), never a guess. What depends on a version is also a line in `ledger-candidates.jsonl` (fields
  as in [enumerate.md](enumerate.md), `"kind": "candidate"`).
- A new form is a lead in your summary, not a name of your own. 
- A line that is no case after all is left out of `out.jsonl`: `back` in `results.tsv` and a row in `back.tsv` with the columns of `candidates.tsv`: the case name in `old`, a
  `reason`, and the state `cannot-build` (with what is missing), `open`, or `removed` with `into`.
- Never conclude that no writer makes a form because the traces do not show one.
- A case of another area in `requires` or `files`, when you do not know its name: `ref:<area>/<short description>` as the whole value, never inside prose, never a guessed name.

## Check each record before `DONE`
1. **The mistake on this very image.** Work out what the careless reader returns from the bytes this build leaves, and what a right one returns. If they are equal, change content,
   size, order or neighbour until they differ. Zeros where stale bytes should be, a second copy that agrees, a default equal to the edited value or a single file can hide it.
2. **Every step of every route**, those of the base and parents too: each guard, default and parameter rule holds for this record's options, `requires` and `variants`. The result
   is the named form, not a neighbour.
3. **The layout after an edit**, from the base layout, against every rule of the format: overlap, alignment, bounds, file length, checksums. Each edit names one exact place. Name
   each stored value that becomes stale: copies, counts, sizes, flags.
4. **Nothing else is wrong.** Go through the other structures that the edit touches: beyond what the cause itself leaves, a second broken rule makes this another case.
5. **Every number**, in `how` and `notes` too, against the base layout. Count names, slots, padding and blocks one by one, bytes apart from characters. Where something lies (group,
   chunk, device) comes from the allocator's trace, or is a setting that the build checks. Each device of the image is in `device`, and the volume's size is stated or called free.
6. **The answer, walked from the open or mount** through each gate that meets the edited bytes before the one the case is about: the first that acts decides. What the driver does
   at run time (thresholds, preallocation, what a sync leaves) needs a writer trace or a line you read; else write a `QUESTION:` line.
7. No placeholder is left; `variants` values equal the bytes written; an edit of one field of a group handles the rest; no value collides on another writer's route.

Write the worked numbers of every route in `log.md`; the review computes them again.

**Output:** `out.jsonl` by name, `results.tsv` (`<ID> ok|fixed|back: <why>`, one line per line given), `back.tsv`, `gaps.tsv`, `ledger-candidates.jsonl`, `log.md`.
**Gates:** `results-check.py <out>`, `lint-catalog.py <out> --kind cases --catalog catalog/<fs>`, `check-citations.py <out> --sources catalog/<fs>/sources.json`; with `--sites` for
broken images: the pointer names the line of the `if` or the error call. **Counts:** records by class, back, gaps, leads.

## Part xref: one placeholder (made by the driver; at most 8 turns)
The driver's line has `ref` and `from_unit`. Read only the record that holds the placeholder and search `cases.jsonl` for the case it describes. One fits (of several the most
specific): `resolved.tsv`, one line `<placeholder> <ID>`, the placeholder copied exactly, then `DONE`. None fits, or only partly: no file and no `DONE`; name the form and a pointer
in your summary.
