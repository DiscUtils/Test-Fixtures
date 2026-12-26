# Judge: rule on auditors' findings against the {fs} catalog

Auditors attacked the catalog in `catalog/{fs}/` and reported what they think is wrong or missing. A script has already checked that
their quotes are where they say. Your rulings decide what gets fixed, and they are counted: be exact, and independent of the
auditors' confidence. Auditors were told to find errors, so expect many of their claims not to hold.

**Input.** `{batch}`: one JSON line per group. A group is one claimed problem, with the findings of every auditor who reported it
(`kind`, `record`, `field`, `catalog_says`, `source`, `quote`, `problem`, `test_impact`). If the findings of one group make
different claims, rule on the main one and say in `why` what you did with the others.

**How to read.** Records are pretty-printed one per file in `.corpus-work/{fs}/audit/view/<ID>.json`; the catalog's `.jsonl` lines
are too long to read whole. Sources and their cache folders are in `catalog/{fs}/sources.json`; the rules for placement and
building are `catalog/{fs}/rules.md` and `.claude/skills/_shared/record-format.md` (placement section 8, builds sections 4 to 6,
expected words section 7). Read the cited lines, as much around
them as you need, and any other source that decides the same thing. Use Read, Grep and Glob; assume you have no shell. Read only the views of the records your groups name, and the source lines their
findings quote, with some lines around them.
Evidence must be text you have read in the cached sources: never a commit, mailing-list post or release you remember but cannot
open. A finding that only such evidence would settle is `rejected` with why "cannot be settled from the cache".

**Verdict.**
- `confirmed`: the catalog is wrong, or lacks the form, as claimed.
- `rejected`: the catalog is right, the sources do not settle it, the problem is wording only, or another record already covers it
  (name it in `why`). A group that repeats another group of your batch is rejected as `duplicate of <group>`.
- `spec-silent`: the specification says nothing on the point and the catalog says it does, or only observing the reference reader
  can settle it.

**Severity**, for confirmed only: `major` if a test built from the catalog would be wrong (an offset, size, value, flag, version,
writer, option, build step, placement or expected behaviour is wrong; a build cannot produce the form; a form is missing); `minor`
if the catalog is wrong but no test would change (an imprecise note, a weaker pointer, an extra route that is not needed).

**Error type**, for confirmed only, one of: `missing-form` (no record covers a form a reader can meet), `wrong-layout` (offset,
size, value, flag or structure), `wrong-behaviour` (what the reference reader or checker does), `unbuildable` (a writer, option or
step that cannot produce the form, or a field edit that is wrong), `wrong-version` (release or era), `wrong-placement` (case or
invariant, or scope), `wrong-pointer` (the pointer does not show what the record claims), `other`. A claim about what a writer
tool does or refuses is `unbuildable`, even in `notes`; one about the reader or checker is `wrong-behaviour`. Use `other` only when
none fits, and say why in `why`.

Write `{verdicts}` (the full path, outside your unit folder, which holds only `DONE`), one line per group: `{"group": "<group>", "verdict": "confirmed" | "rejected" | "spec-silent", "severity":
"major" | "minor" | null, "error_type": "<type or null>", "why": "<one or two sentences>", "evidence": "<tree:path:line or record
ID>", "fix": "<for confirmed: the change the record needs, as exactly as you can>"}`. Write lines as you go. Change nothing else.
A `fix` that changes a build must leave the image valid apart from the one intended difference: work out the resulting layout
(regions, structures, sizes, file length) and check it against every rule, not only the one the finding is about.
Reply with the counts per verdict.
