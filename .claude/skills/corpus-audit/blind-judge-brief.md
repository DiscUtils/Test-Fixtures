# Judge possible gaps of the {fs} catalog

`{batch}` holds needs that a matcher found `partly` held or `absent`, already grouped by what they are about. For each group, read the cited
source yourself, search `{index}` with your own words, and open the nearest records. Then write one JSON object per group to `{verdicts}`:
`{"group": "...", "verdict": "gap|widen|held|ruled-out|no", "severity": "major|minor", "records": ["..."], "form": "<exact form or break
that the new test needs>", "wrong": "<what a program with the mistake shows, and why none of today's disks shows it>", "place": "<an existing disk that can
take the form without disturbing its own cases, or 'own disk' and why>", "reason": "..."}`

- `gap`: a real disk can have it, a plausible program gets it visibly wrong, and no disk of the set would catch that. `major` when files,
  names, sizes, contents or a wrongly accepted disk are at stake.
- `widen`: the record exists, but its form or its disk is too narrow to catch the mistake.
- `held`, `ruled-out`, `no`: as it says, with the record, the rule or the reason.

The set is kept small: one disk per rule, a second only for a really different failure, no variants of a value that the same line of a
program handles. A gap that nothing but a bit pattern tells apart is `no`. Confirm what is there, don't fill a quota.
