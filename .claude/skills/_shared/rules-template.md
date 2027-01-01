# Template: `rules.md` and `causes.md`

`catalog/<fs>/rules.md` holds what the shared texts leave to one format and repeats nothing general. When it changes, and who may change it: [conventions.md](conventions.md)
section 0, "The rules file".

1. Before the pilot, copy the first part below the line and answer each question from the sources, or put it to the user together with the scope questions. No question stays
   unanswered; "none" is an answer.
2. Add the pilot's exceptions (section 1) and rulings (section 7), each as an answer of the user, marked `(user, <date>)`.
3. Freeze it as version 1. Section 8 alone is written later: with the format's first fixture, approved by the user; keys added afterwards are reviewed with the fixture that needs
   them.
4. Fill `causes.md` in step 3 (model at the end). It is not frozen: a new cause with a source adds a line.

---

# Rules for `<fs>` records

**Version:** 1, frozen `<date>`. **Record format:** version 6. **Changes:** none yet (one line per later version: number, date, the user's decision, the migration).

A rule marked (user, date) is not reopened by a worker or reviewer.

## 0. Run facts
- Sources: `<name>` `<tag or revision>`, as in `sources.json`. Authority: `<source>`, class `<specification | reference-implementation | reverse-engineered>`.
- Cut-off: `<a real tag: the first release the sources cover, or the user's later one>`.
- Variants of the format in this catalog, and how a record says which it means (`requires`, `variants` or prose): `<list, or one only>`.
- Areas: `areas.tsv`. Who owns a topic that touches several: `<list>`.

## 1. Scope
- What is valid: `<the specification decides: which documents and extensions | the original program decides>` (user, `<date>`).
- Does the original program accept more than the text says? `<the leniencies known so far, or none>`
- Exceptions to the default scope (conventions section 7): `<exception>` (user, `<date>`)

## 2. Writers and readers
- Reference writers: `<driver, official tools, earlier drivers with until>`. Common writers and foreign creators: `<list, or none>`.
- Debugging tools (never writers): `<debugfs, xfs_db, ...>`.
- Reference reader: `<reader>`. A working system that is not ours and reads valid images: `<system>`. Outside readers for broken images, at least two of different origin:
  `<list; which are checkers>`.
- Systems that differ from the reference reader: `<system: where, or none known>`.

## 3. Checker, log and reading
- Checker: `<tool, or none>`. Repair run: `<command line>`. Its exit code on a sound volume: `<code>`.

| Verdict | `<checker>` result | Example, ext4: `e2fsck -f -y` |
|---|---|---|
| clean | `<result>` | exit 0 |
| repaired | `<result>` | exit 1 or 2 |
| problem left | `<result>` | exit 4 |
| stopped | `<result>` | exit 8 and above |

- Results that do not follow the table: `<e.g. a state flag that forces "repaired">`.
- The log: `<journal or log, or none; what a replay by the reader, and by the checker, writes>`.
- Opening and reading, with the commands run: `<mount and file reads | attach and range reads | ...>`.
- Known disagreements of the authority and the reference reader: `<list, or none known>`. The order of truth decides (conventions section 5).

## 4. Keys and build host
- Option keys (`keys.tsv`, from the recipe lists): `<tool>:<option>` for `<tools>`; `<tool>:env` for `<tools that read variables>`; `<file>:<key>` for `<files>`.
- Settings that look like actions, and actions that look like settings: `<list, or none>`.
- Standard build host: `<OS, driver version, tool versions, modules>`, also in `sources.json` `environment`. Set up once by a person: `<VM, group membership, or none>`.
- Closed writer: `<traces/base-<writer>.md per default base, made by a script unit on that host: structure offsets, marked observed; or none>`.

## 5. Field edits
- References to a structure that an allocator placed, a closed list: `<the block named by <field> of <object>>`, `<the block at file offset <n> of inode <n>>`. Locators:
  `locators.tsv`.
- Values: `<notation of integers with byte order, byte strings, fills>`. Expressions over named fields of the base: `<allowed where ..., or not>`.
- Structures stored compressed: `<which, and the writer option that stores each uncompressed; or none>`.

## 6. Objects and granularity
- Objects of the variation table: `<one per object that a reader resolves, with its structs>`.
- What one case is here, where the rule book leaves room: `<fixed by the pilot>`.

## 7. Format-specific rulings
- `<ruling>` (user, `<date>`)

## 8. Scoped view keys
`<not yet reviewed | reviewed (user, date)>`. Every value that the original driver gives for an entry or the volume, not only those that today's cases need, since it may be hard to
get later. What only dump tools show is a fact of the tally, not a key. `lint-fixture.py` reads this table; a `|` in a cell is written `\|`. **Kind**: `named` (a word, a list of
flag names, `unknown_0x...`), `number` (or a list), `text`, `object` (a list or object); `null` fits all. **Source** is always `reader`. A structure that no driver interface gives
(ext4's inner extent tree levels) is a fact only, no defect.

| Key | Meaning | Kind | Encoding | Source |
|---|---|---|---|---|
| `<fs>:<name>` | `<what, on which line (volume or entry), from which driver interface>` | `<kind>` | `<unit, raw native value, flag names>` | `reader` |

---

# Causes of damage in `<fs>`

One row per state that a known cause leaves; a record's `cause.key` names it, and `kind` is the letter of case-rules B. The state is what is on the disk after it, whole sectors
with stale checksums and counts.

| Key | Kind | Cause | Written | Not written | Source |
|---|---|---|---|---|---|
| `extend-chain-first` | a | `<writer>` extends a file, stopped between two writes | the longer chain | the size in the directory entry | `<source:path:line of the order of the writes>` |
| `image-cut` | c | a copy ended early | everything before the cut | everything behind it | `<bug report, or: any format>` |
| `<key>` | e | `<program and version>` | `<what it writes>` | `<what it leaves out>` | `<bug report, source line or checker test>` |
