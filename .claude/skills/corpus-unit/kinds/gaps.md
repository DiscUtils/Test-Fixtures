# Kind: gaps (coverage in step 3, the closing checks in step 8)

Seven parts. `read` and `skim` are units like others. `list` to `judge` are run by `blind-review.py`, which cuts the text under each `## Part` heading and fills the words in
braces; `sample` by its brief. A part must therefore make sense alone.

## Part read: files that nobody has read
**Brief supplies:** files of about 10,000 lines (`tree path lines signals`) or leads. Read each file whole, by range, for structures, values, checks and forms that no case or
candidate has; search both files before you write. A test of the checker is covered when its damage is; a test on a form that nothing has is a candidate. Codec internals are none
(rule book, E).
**Output:** `stubs.jsonl` (fields as in [enumerate.md](enumerate.md), `"kind": "candidate"`, ids `R-<unit>-<n>`), `skipped.tsv` (`tree path reason`: cannot affect the disk), `leads.md` (`object dimension class` for the variation
table), `out.md` (per file: covered by which, new, or set aside), a `READ` line per file.
**Counts:** read, set aside, candidates.

## Part skim: files without a known name in them
**Brief supplies:** a directory's files, in the same columns. From the name and the first 40 lines: set aside what cannot affect the disk or its reading (build glue, translations,
harness, memory only, manual pages that repeat options); everything else, and all that you are unsure of, is to be read. Judge test suites, tables and documents by content.
**Output:** `skipped.tsv` (`tree path reason`), `to-read.tsv` (`tree path why`); each file in exactly one. No `READ` lines: a skim is no read.

## Part list
You are {name}, {lens}. You know nothing of the project that asks and must not look for its results: read only the material below and what it refers to in the source folders. Never
open a folder named `catalog`, `images`, `traces` or `.corpus-work` (apart from your own), nor a skill or document of the project.

Material: {material}

Someone writes a new program that reads {fs} disks: it lists folders, reads files and attributes, or maps volumes, and never writes. Read every line of your material, at most 300
at a time, and list each thing on a disk that such a program can get wrong while everything else works:
- each form of a field, structure, tree, list or name: smallest, largest, empty, absent, older, optional; a flag that changes how something else is read; two features in one;
- states that a crash, an old or foreign writer, a resize or a conversion leaves;
- damage that the code checks for or fails to: what a careful reader does and what a careless one shows;
- what the code accepts although the text does not allow it.

Leave out what only a writer, a cache or a user interface sees, the inside of compressed streams, and what no disk can hold. A remark or a single comparison counts as much as a
large function.

Write `needs.jsonl` in `{folder}`, one object per line, as you go: `{"kind": "form|state|damage", "need": "<what is on the disk: structure, field, value, relation>", "wrong":
"<what a program that misses it shows>", "source": "<tree>:<path>:<line>[-<line>]", "quote": "<one line, verbatim>"}`. One need per line, no two that the same few lines of a
program settle. Write `chunks.tsv` (`<file>\t<line range>\t<needs from it>`) with every chunk, also those that gave none. End with an empty `DONE`; reply with two lines: chunks
read, needs written.

## Part match
`{needs}` lists what a reader of {fs} must handle, by people who never saw the catalog. For each need, search `{index}` (one line per case) and `candidates.tsv` for its fields,
constants and words, open the view of each case that may hold it (`{view}/<ID>.json`), and compare the form, not the words. Write to `match.tsv` in `{folder}`:
`<number>\t<verdict>\t<case names or candidate keys>\t<reason, one sentence>`. Verdicts:
- `held`: a case has this form and a program with this mistake fails on its disk. Only a case that you opened.
- `partly`: a case is near, but its disk would not catch the mistake; say what is missing. In doubt between the two: `partly`.
- `absent`: neither case nor candidate. Name at least three different searches.
- `ruled-out`: a candidate has it and gives a good reason, or `rules.md` or the rule book leaves it out. Name the row or rule.
- `not-a-need`: the source does not say it, or no reader could show a difference.

End with an empty `DONE`; reply with the count per verdict.

## Part group
`{needs}` has tab-separated: number, worker, verdict, need, nearest cases, reason. Put each number in exactly one group: the same structure and the same mistake, so that one disk
would settle all. Two mistakes about one field stay apart. Do not judge whether a need is right. Write `{folder}/groups.jsonl`, ordered by structure: `{"title": "<structure: form
or damage, and the mistake>", "needs": [<numbers>]}`. Count that every number occurs once. End with an empty `{folder}/DONE`; reply with the number of groups.

## Part judge
`{batch}` holds groups of needs that a matcher found `partly` or `absent` in the {fs} set. Read `.claude/skills/_shared/case-rules.md` whole. For each group read the cited source,
search `{index}` in your own words and open the nearest cases. Write one object per group to `{verdicts}`: `{"group", "verdict": "gap|widen|held|ruled-out|no", "severity":
"major|minor", "records": [], "form", "wrong", "class", "place", "reason"}`.
- `gap`: the rule book gives it a class, and no disk of the set catches the mistake. `form` is exact, `wrong` the sentence. `major` when files, names, sizes, contents or a wrongly
  accepted disk are at stake. It becomes a candidate and is judged like any other. `place`: the shared disk that can take a valid form, or `own disk`.
- `widen`: the case is there, but its form or disk is too narrow. `held`, `ruled-out`, `no`: name the case, rule or reason. Confirm what is there; there is no quota.

## Part sample: finished cases against sources and image
**Brief supplies:** `sample.jsonl` (per line `n`, `id`, `image`, and the record without `class`, `cause`, `guard`, `check` and `expected`), `answers.jsonl` (what was taken out,
and the manifest's `expect`), and how to read the image and its dump. The `id` there has no class word (`FAT-CHAIN-042`). You have not worked on this format; look at no earlier
notes or reviews. For each line:
1. From image or dump: does the disk hold what `scenario` says, at the offsets and values of the build, and nothing else that is wrong?
2. From rule book and sources: which class is it, what must a right reader do, what fails, what still reads? Write that to `own.jsonl` (`n class result fails still_reads`) for the
   whole sample **before** you open `answers.jsonl`.
3. Compare. Where you differ, read the source again and say who is right. Where the specification is silent, an answer that fills the gap is no mistake; a claim that it says so is.

**Output:** `verdicts.jsonl`, one line per line of the sample, in order: `{"n", "id", "kind": "<class>", "verdict": "correct|error|cannot-tell", "severity": "major|minor"|null,
"what", "evidence": "<pointer, or offset in the image>"}`. `major` is a mistake that changes a test: class, offset, value, version, writer, answer, or an image without its form.
Correct nothing.
**Counts:** correct, major, minor, cannot tell; the worst errors, with the mechanism behind each.
