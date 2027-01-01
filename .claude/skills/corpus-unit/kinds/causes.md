# Kind: causes (step 3)

One unit per format writes `causes.md`: the states that known causes leave on the disk. A damage case names one of its keys, so a cause that is missing here keeps real damage out
of the collection, and one that is invented lets fabricated damage in.

**Brief supplies:** the traces that hold write order (driver, log, checker), the lists of checker tests, and the sources with changelogs. No packet.
**Read:** the rule book, part B; the model in `rules-template.md`; the traces by heading.

## Method
1. Say first, in a few lines, how the format writes: what is written in which order, where it flushes, what makes a change final, and what a log or a copy repairs. All else
   follows.
2. **a, interrupted:** walk each operation that writes more than one block (create, append, rename, delete, truncate, resize, convert, format, log replay). For each point where
   power can go: which blocks are new and which are old. Add a drive that ignores the flush only where the format relies on one.
3. **b, lost sector:** for each structure, what a zeroed or stale sector or block of it leaves, in whole sectors of the device or whole blocks.
4. **c, cut off:** what lies at the end of a volume, and what of it is lost first.
5. **d, second copy:** each structure that is stored twice; who writes the copy, when, and so how it can be older or differ.
6. **e, program:** bug reports, changelogs, checker tests and source comments that name a program, a version and the state it left. Each needs the reference; "a buggy writer" is
   none.
7. A state that the format itself marks and says how to recover is valid: list it under `marked`, not as damage. A state that a commit order makes impossible is written down as
   such.

Judge no reader and name no case here. A state for which you find no source gets no key.

## Output
`causes.md` in your folder (the orchestrator installs it in `catalog/<fs>/`): the write model; the table of the template (`Key`, `Kind`, `Cause`, `Written`, `Not written`,
`Source`), one row per state, stale checksums and counts named under `Not written`; below it the marked states and the operations that leave nothing. A key is short and stable,
since records name it. `stubs.jsonl`: a candidate line (fields as in [enumerate.md](enumerate.md), `"kind": "candidate"`, ids `D-<n>`) for each state that a reader can meet and that no candidate or case has.

**Check:** every key is unique and has a source; every operation of the driver trace that writes twice was walked; every structure that is stored twice is under d.
**Gate:** `check-citations.py stubs.jsonl --sources catalog/<fs>/sources.json`. **Counts:** keys per letter, marked states, candidates.
