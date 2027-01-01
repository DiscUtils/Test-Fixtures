# Kind: judge (step 4)

Decides with the rule book which candidates become cases. Three parts, in this order: `pairs` joins what is the same, two units of `judge` rule on each candidate without seeing
each other, `decide` settles where they differ. **Read first, whole:** [case-rules.md](../../_shared/case-rules.md). It decides, not your taste, and not what this file or a record
says of it.

## Part pairs: one form, one line (one unit per area)
**Inputs** in `.corpus-work/<fs>/union/`: `<area>.jsonl` (candidate lines), `<area>.tsv` (`status p1 p2 id feature scenario`; status `matched`, `only-pass-1`, `only-pass-2`),
`dups.tsv` (pairs from `find-dups.py`). Both files of pairs name a line by its `key`. A pair across areas belongs to the unit of its first line.
- Decide every proposed pair with a line of yours. Then compare by meaning each `only-pass-2` line with the `only-pass-1` lines, sorted by structure: the script misses most pairs.
- Two lines are one when one disk would hold both and one mistake fails both. Another writer of the same form is the same form. The two sides of a threshold are two.
- The line of pass 1 survives, with its id, the anchors and pointers of both, and the clearer sentence.

**Output:** `decisions.tsv` (`a b decision`; `merged into <key>` or `keep-apart`), `merged.jsonl` (the lines left, by id), `recall.tsv` (`feature matched only_pass_1 only_pass_2`,
counted after your decisions; `feature` holds the area). **Check by script:** each pair is decided; lines before = after + merged. **Counts:** pairs by decision, lines before and
after, recall.

## Part judge: two units per area, blind
Agent `corpus-judge`. **Brief supplies:** the batch (at most about 40 lines of `merged.jsonl`), the area, the output folder. Do not look for the other judge's folder, and do not
infer a class from how a line is worded. **Also read:** `causes.md`, whole; the cited source lines; rows of `locators.tsv` for the structures; the reader trace by heading, where a
line needs it.

For each line, in this order:
1. **On disk, and met by a reader?** Else no class.
2. **The sentence.** Write it yourself, both halves, before you look at the class. If you cannot, the line has no class.
3. **The class**, exactly one, by part B, asked in the order `VAL`, `DMG`, `GRD`, `CHK`. For `DMG` compare the form with the row of `causes.md` that you name: the disk must have
   the shape which that cause leaves. None fits: no class.
4. **The fields of the class**, below. A key that `causes.md` lacks is named in `reason`, never made up.
5. **Same sentence** as another line of the batch or a case of the area (`cases.jsonl`, by `rg`): the one whose disk shows the mistake best stays, the others name it in `into`.

**Output:** `classes.tsv`, a header and one row per line of the batch, in its order. The nine columns of `candidates.tsv` in
their order, then `cause cause_key guard structure bound check sure`; a cell that does not apply is empty:

| Column | Holds |
|---|---|
| `key` | from the line, exact |
| `state` | `wanted` with a class; `open` without one; `removed` when `into` is filled |
| `class` | `VAL`, `DMG`, `GRD`, `CHK` or empty |
| `form`, `mistake` | what is on the disk; your sentence |
| `pointer` | the place that decides: the text, the writer, the cause's reference, or the loop without a limit |
| `reason` | the rule that decided, by its number or letter, and why in one sentence |
| `old` | empty, or copied from the line |
| `into` | the key or case with the same sentence |
| `cause`, `cause_key` | DMG: letter `a` to `e`; the key in `causes.md`. For `e`, `pointer` is the reference |
| `guard`, `structure`, `bound` | GRD: `loop`, `outside`, `zero`, `past`, `escape` or `seen`; the name in `locators.tsv`; for `outside` and `past`: `container`, `volume` or `wrap`. For `seen`, `reason` names the reader and version |
| `check` | CHK: `magic`, `unknown` or `checksum`; `structure` holds what carries it |
| `sure` | `yes`, or `no` with the question in `reason` |

Being unsure is no reason for a class: write `open`. Neither is a reader's refusal, nor that a checker has a message for it.
**Check:** one row per line; every `wanted` row has its class's fields and no others. **Counts:** rows by class, open, removed, not sure.

## Part decide: one unit per format or group of areas
**Brief supplies:** the two `classes.tsv` of each batch, without their authors, and `dups.tsv` over all sentences.
- Rows that agree in class, fields and meaning of the sentence: copy the clearer one. Rows that differ: read the source and rule. If it stays unclear, the row is `open`.
- Then across areas: the same sentence is one case, named by the structure the case is about. Keep the limits of the rule book per structure, kind and bound; the surplus is
  `removed` with `into`.
- A question that the rule book does not answer goes in your summary, for the user.

**Output:** `classes.tsv` with all rows (`assemble-stubs.py --classes` reads it), `decisions.tsv` for pairs across areas, and `differences.tsv` (`key field first second ruling
why`). **Counts:** rows agreed, ruled, left open; per class.
