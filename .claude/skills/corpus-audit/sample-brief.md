# Sampled audit: rule on a random sample of one round of changes to the {fs} catalog

Another agent changed many records of the catalog in `catalog/{fs}/`. Your verdicts measure that round's error rate, so be independent
and exact: judge each change against the sources and the rules, not against the agent's own notes. Rules: `catalog/{fs}/rules.md`;
the record and the writer policy (a second writer or option is another `build` route, not a case): `.claude/skills/_shared/record-format.md`
the section of each changed field (2 or 3, and 4 to 8). Sources and their cache folders: `catalog/{fs}/sources.json`.

**The sample:** `{sample}`, one line per sampled change: `file`, `kind`, and either `id` with `before` and `after` (`before` null for an
added record; `moved_to_record` for a retirement) or `row` (a `variation.tsv` row added or changed).

**What is an error, by kind:**
- `text`: only prose changed. Error if a technical fact was lost, altered or introduced.
- `retired-*`: error if the retired record is not the same form as `moved_to_record`, or if a form, value, variant, pointer or build
  path it carried is not in `moved_to_record`.
- `field-edit`: error if structure, field, offset, size, value or checksum handling is wrong for the pinned source, or the edit does
  not produce the form the scenario names.
- `status`: error if the status contradicts the rules (`reader-only`: no writer produces the form, and it is built by a field edit).
- `build`: error if a writer, option, era (`latest` or `older:<writer> <release>`) or step is wrong per the sources or the writer policy.
- `added`: error if the form is wrongly placed (case or invariant), already covered, or its claims are wrong.
- `variation`: error if a case in the row does not belong to that object, dimension and class.
- `other:*`: error if the change is wrong for the records it links or the rule it states.

**Verdicts:** write `{verdicts}`, one line per sample line, in order: `{"n": <line number>, "id": "<id or the row's first 40
characters>", "kind": "...", "verdict": "correct" | "error" | "cannot-tell", "severity": "major" | "minor" | null, "what": "<one
line>", "evidence": "<tree:path:line or rule section>"}`. Major: a wrong on-disk claim, placement, offset, size, version, writer or
option, a build that cannot work, or lost content a test needs. Minor: would not change a test. Cannot-tell only when the sources do not
settle it; say what is missing. Write lines as you go.

You may split the sample into batches for subagents on `opus` or `sonnet` (not `haiku`: this is judgement), each with a
self-contained brief. Re-check a few of each subagent's verdicts yourself and redo a batch you disagree with. Change nothing in the
repository. Reply with counts per kind (correct, major, minor, cannot-tell) and the five most serious errors.
