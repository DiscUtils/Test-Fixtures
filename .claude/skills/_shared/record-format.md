# Record format

**Version:** 5. The one source for the catalog's records and their vocabulary: every field of a case and an
invariant, every allowed value with the test Phase 2 uses to observe it, placement, writers, and the general rulings.

A brief names the sections a unit needs (`record-format.md` section 6), and a run plan's `packet.rules` names them as `rf<n>`
(conventions section 0). The words outside the record are in [glossary.md](glossary.md); the process is in
[conventions.md](conventions.md).

| Section | What it holds |
|---|---|
| 1 | Versions, the rules file, and what a format fills in |
| 2 | The case record |
| 3 | The invariant record |
| 4 | Build routes: `build` and `break` |
| 5 | Field edits: references and checksums |
| 6 | `requires`, `excludes`, `variants` |
| 7 | `expected`: the words and their tests |
| 8 | Placement: where a form goes |
| 9 | Writers and their roles |
| 10 | What Phase 2 builds and observes |
| 11 | The variation table |
| 12 | Pre-flight: the known questions |
| 13 | Format-specific: what the catalog's `rules.md` fills in |

A ruling in this file is a user decision and is not reopened by a worker, reviewer or settler. A question this file does not
answer goes to the user (conventions section 0, "The orchestrator never rules").

## 1. Versions and the rules file

- Each catalog's `rules.md` names the record-format version it follows in its header (`**Record format:** version 5`) and holds
  only what this file leaves to the format (section 13). `lint-catalog.py` reports a `rules.md` that names an older version or none.
- A new version of this file comes only from a user decision. Catalogs behind it are migrated by a script unit and a fix pass, as a
  new `rules.md` version is (conventions section 0, "The rules file").
- "Format-specific: in the catalog's `rules.md`" in a section below names something each format fills in; section 13 lists them.

## 2. The case record

A record is structured where a script or Phase 2 consumes it, and prose everywhere else. A record is a scenario a reader can meet,
with enough structure for Phase 2 to build it: when in doubt, record it with `confidence: hypothesis` and say in `notes` what it is
inferred from. One JSON object per line in `cases.jsonl`, sorted by ID:

```json
{
  "id": "EXT4-SYMLINK-007",
  "area": "links",
  "feature": "EXT4-SYMLINK",
  "scenario": "Fast symlink that also owns an external xattr block",
  "status": "hypothesis",
  "confidence": "sourced",
  "build": {"by": "writer", "writer": "ext4 driver", "options": [], "era": "latest",
            "how": "mkfs with 128-byte inodes; create a short symlink, then set an xattr too large for the inode"},
  "requires": [{"option": "mkfs.ext4:-I", "value": "128"}],
  "excludes": [{"option": "mkfs.ext4:-O", "value": "inline_data"}],
  "expected": {"reader": "reads-as-valid", "checker": "no-change",
               "logical_effect": "readlink returns the short target; one xattr trusted.big"},
  "variants": [],
  "applies_to": ["symlink"],
  "interacts_with": ["EXT4-SYMLINK-001", "EXT4-XATTR-002"],
  "supersedes": null,
  "superseded_by": null,
  "pointers": ["linux:fs/ext4/inode.c:154 ext4_inode_is_fast_symlink"],
  "notes": "A reader that decides fast-vs-slow from block count == 0 misreads this."
}
```

| Field | Meaning |
|---|---|
| `id`, `area`, `feature` | Identity (conventions section 2). `area` is the discovery area that owns the record |
| `scenario` | One line, no hedging: the on-disk form a reader meets. A case names one on-disk form; an operation is not a case (below). Uncertainty goes in `confidence` and `notes` |
| `status` | `hypothesis` (not yet built; every record leaves Phase 1 so, or as `reader-only`), `reader-only` (no writer produces it, or none creates it; built by a field edit), `proven`, `could-not-trigger`, `not-relevant`, `retired`. `proven`, `could-not-trigger` and `not-relevant` appear only on records of fixtures built per case (below); Phase 2 sets no status. `renumber.py` deletes `retired` records at the end of Phase 1 (conventions section 2) |
| `confidence` | `observed` (seen on a running system; set with `expected.observed` on records of fixtures built per case), `sourced` (a pointed-to source states it), `hypothesis` (inferred: from structure, from a reader's needs, from analogy, from memory). Never `sourced` from memory. Under a `reverse-engineered` authority, `sourced` needs two independent descriptions |
| `build` | How Phase 2 builds it: one route or a list of routes (section 4) |
| `requires` / `excludes` | The settings the packer keeps apart (section 6) |
| `expected` | `{"reader", "checker", "logical_effect"}`: what the reference reader and checker do, in the words of section 7, plus prose. `expected.observed` (an object) is on records of fixtures built per case; Phase 1 never writes it |
| `files` | Only when the image is more than one file: `[{"role": "image"}, {"role": "parent", "case": "VHDX-DIFF-001"}]`. Roles: `image`, `descriptor`, `extent`, `parent`, `log`, `journal`, or one the format names. Absent means one file, role `image` |
| `device` | Only when where a structure sits depends on the device: `{"sector_size": 4096, "length": "<bytes, or 'grown by 1 MiB after creation'>"}` |
| `reader_parameters` | Choices a reader makes that change the expected result: `{"oem_code_page": "cp437"}`, `{"prefer": "rock-ridge"}` |
| `lookup` | Lookup vectors where name matching is the point: `[{"name": "README.TXT", "opens": "subject"}, {"name": "readme.txt", "absent": true}]` |
| `variants` | Values of one setting that must each appear in some image (section 6) |
| `applies_to` | Kinds of object the case can sit on; do not create one case per kind |
| `interacts_with` | Cases whose form or reading logic changes in combination (a shared field or space), and history links between live forms. Mirrored by script |
| `supersedes` / `superseded_by` | One ID each: a past form and the live form that replaced it; the newer `supersedes` the older. Both get built. Mirrored by script. Only a past form has `superseded_by` (below) |
| `pointers` | Where the scenario comes from: a lead for Phase 2 and the reviewer, not a proof; `check-citations.py` checks only that it exists. Each is one word, then free text (the symbol): `[source:]path:line[-line][@tag]` (the source name from `sources.json` when the path is ambiguous; `@tag` for a past form at an older tag), a spec section `<source> <section-number>`, a commit, or an anchor key. Paths with spaces are not supported. Empty only for `confidence: hypothesis`, which may point at the structure it reasons from. Point at the place a builder or reviewer should look first |
| `retired_reason`, `moved_to` | For `retired`: `wrong`, `duplicate` (`moved_to` the record kept, of the same kind), `out-of-scope` (an operation moved to `writer-recipes.jsonl` names the recipe in `moved_to`), `moved-to-invariant` (a case; `moved_to` the invariant), `moved-to-case` (an invariant; `moved_to` the case). Never for lack of a writer |
| `notes` | Prose: rationale, history, the release that introduced it, what a reader gets wrong |
| `open` | Only while something is unresolved: `[{"question", "kind": "user" or "dispute", "unit"}]`, written by `set-open.py`. Removed when answered; no "Current as of" line is written while any record has one |

**The records are frozen in Phase 2.** Phase 2 writes no record field (`trigger`, `proof`, `producible_by`, `expected.observed`),
and no status moves to `proven`. A form's status lives in the **checklist** `catalog/<fs>/checklist.tsv`, derived by
`tools/corpus/common/checklist.py` from the frozen records, the case rules and the fixtures' tallies and build logs. One row per
case or invariant (IDs unchanged):

| Column | Meaning |
|---|---|
| `id`, `kind`, `area` | The record's ID, `case` or `invariant`, its area |
| `form`, `pointer` | What it is (the scenario or rule, short) and its first source pointer |
| `rule` | The case rule over the image tally's facts that shows the form (`catalog/<fs>/case-rules.tsv`, one rule per case; the facts are listed in `facts.md`); `-` when the dumps cannot show it |
| `origin` | `writer` (a current writer produces it), `old` (an older writer), `foreign` (another writer), `field-edit` (made by editing a field), `broken` (an invariant's break) |
| `scope` | `object` (a file, directory, link: per object) or `volume` (superblock, groups, journal: per volume) |
| `home` | The fixture whose build log aims at the case (`cases_introduced`): the base fixture when the format tool's defaults can hold it, else the topic fixture (corpus-build, "Where a case goes") |
| `contained`, `contained_by`, `first_path` | Mark 1: the fixtures that hold it; how that is known (`tally`: the case rule holds on the image; `proven`: proven by the per-case route; `claimed`: only a build record names it); where the first fixture holds it |
| `reads` | Mark 2: the parser reads it (`ok`, `fail`, `-`), from `catalog/<fs>/results/*.tsv` |
| `writes` | Mark 3: the parser's own output contains it and reads back (`ok`, `fail`, `-`) |

Build routes, tool recipes and writer eras are not in the checklist; they stay in the frozen records, where a gap fixture for a
field-edit, old-writer or broken form still reads them.

**Phase 2 fields** (on records of fixtures built per case, with the shapes the first ext4 fixture used; no new ones are written):

| Field | Meaning |
|---|---|
| `trigger` | The repository path of the trigger script, `catalog/<fs>/triggers/<ID>.sh` (conventions section 4). A field edit's resolved reference (section 5) is written in that script |
| `proof` | The repository path of the proof script, `catalog/<fs>/proofs/<ID>.sh` |
| `producible_by` | Who can write the form today, decided from the route that built the proof's fixture: `latest-driver` (the pinned driver writes it), `latest-tools-option` (the latest format tools write it with an option of the route), `format-tools-only` (only the format's tools write it, with no special option), `older-driver: <version>` (only an older driver, at the version that built the fixture), `none` (no writer: a field edit, a `reader-only` case or an invariant's break) |
| `expected.observed` | `{"reader", "checker", "fixture", "driver", "tools", "at"}`: the observed words of section 7 (the case's `isolated` words when its fixture is packed and they were needed), the slug of the fixture that proves it, the reader as the manifest's view names it, the format tools and their versions, and the observation's time. A role with no word (a format with no checker) is left out |

*Lint:* `producible_by` of a proven case is one of the five values (`lint-catalog.py --proved`).

**A past form** is a form no writer in `writers` produces at its latest release, whatever the default. A
past form has an `older:` default route, may have `superseded_by` and may say "Past form" in its scenario. A live form, even a
deprecated or non-default one that the latest writer still writes, has none of the three: its default route is `era: latest` and
older-writer routes follow as further routes. A history link still wanted between live forms goes in `interacts_with`. *Lint:*
`superseded_by`, "Past form" in the scenario and an `older:` default route occur only on a case with no `era: latest` writer route.

**One state, one record.** An on-disk state is held by one record, placed by section 8. A second record of
the same state is retired as `duplicate` (or `moved-to-invariant` / `moved-to-case`) with `moved_to`, and its route is kept as a
further route of the survivor, with any worked numbers. Two records that state one rule are merged the same way: one rule, one record (section 3). The retired record's break becomes a
further element of the survivor's `break` (section 4).

**A case names an on-disk form.** An operation (resize, compact, convert, mirror), an observation of a program, or writer behaviour
not visible on disk goes to `writer-recipes.jsonl`: `{"id": "<FS>-R-<NNN>", "what", "writer", "options", "pointers", "forms":
["<case IDs it produces>"]}`; the forms it leaves on disk are cases. A volume-wide setting whose every value a reader must handle is
one case with `variants`.

## 3. The invariant record

One JSON object per line in `invariants.jsonl`, IDs `<FS>-INV-<AREA>-<NNN>`:

```json
{
  "id": "EXT4-INV-DIR-007",
  "area": "dir",
  "rule": "A directory entry's rec_len keeps the entry inside its block and is at least 12 plus the name length rounded up to 4",
  "status": "hypothesis",
  "confidence": "sourced",
  "break": {"base": "EXT4-DIR-001",
            "edits": [{"structure": "ext4_dir_entry_2", "field": "rec_len", "offset": 4, "size": 2, "value": "block size + 4"}],
            "checksum": "leave-stale",
            "also_breaks": ["EXT4-INV-CSUM-004"],
            "how": "second entry of the first directory block; the directory block checksum is not recomputed"},
  "expected": {"reader": [{"path": "read", "action": "error-on-access", "depends_on": "errors="}],
               "checker": [{"tool": "e2fsck", "action": "fix-discards-data", "problem": "PR_2_DIR_CORRUPTED"}]},
  "applies_to_cases": ["EXT4-DIR-001"],
  "examples": ["e2fsprogs tests/f_baddir"],
  "pointers": ["fs/ext4/dir.c:92 __ext4_check_dir_entry", "e2fsck/problem.c:1569"],
  "notes": ""
}
```

| Field | Meaning |
|---|---|
| `rule` | One sentence a test can break: the structure, the field, the condition (below) |
| `break` | How Phase 2 makes the failure image: one element or a list (section 4) |
| `expected.reader` | One entry per path where the reader differs: `{"path", "action", "depends_on"}`, the path one of `mount`, `attach`, `open`, `read`, `write`, actions from section 7. An entry that holds for one element of a `break` list only names it: `"element": <index in break>`. A check made only on allocate, free or lazy-init paths is a `write` entry. `depends_on` names the mount option or volume setting the action depends on (ext4 `errors=`). At least one entry |
| `expected.checker` | `[{"tool", "action", "problem"}]`, with the problem code where there is one, and `element` as for the reader. Left out when the format has no checker |
| `applies_to_cases` | The cases whose form the rule constrains |
| `examples` | Test-suite images that break the rule (e2fsprogs `tests/f_baddir`) |
| other fields | `id`, `area`, `status`, `confidence`, `pointers`, `retired_reason`, `moved_to`, `notes`, `open` as in section 2 |

**One record per rule**, not per check site, problem code or test. A rule two areas both state is one record under the area that
owns the structure. For a specification, rules come from the MUST and SHALL sentences about stored bytes
(`lists/invariant/spec-rules.tsv`); SHOULD and MAY sentences are leads, and one may define a permitted variant, which is a class in
`variation.tsv` (section 11), not an invariant. Not invariants: a rule about a program's behaviour rather than stored bytes, an
evaluation order, a state the text permits.

**The rule describes valid images.** Every form a writer produces stays inside the rule, even when the
checker flags it (that reaction goes in the case's `expected`). An exception or qualifier stays in the rule only when it names the
writer-made case that would otherwise fall outside it (EXT4-INV-JOURNAL-013 keeps its mke2fs exception, naming EXT4-JOURNAL-009);
a qualifier no program needs is dropped ("on a volume marked valid"); a program that refuses more than the rule says is noted in
`expected` prose, not written into the rule. So no state is both a case and an invariant.

## 4. Build routes: `build` and `break`

**`build`** is one route or a list of routes; the first is the default, which Phase 2 packs by. A route is one of:

- `{"by": "writer", "writer", "options", "era", "how"}`: the writer as `sources.json` `writers` spells it, its options as Phase 2
  will run them (elements free: strings or objects), its era (`latest`, or `older:<writer> <release or era>` when the latest no
  longer writes the form; coarse, enough to choose a build environment), and the steps in prose.
- `{"by": "field-edit", "base", "edits", "checksum", "how"}`: a base form (a case ID, or `fresh image` with its writer and options
  named in `how`), each edit `{"structure", "field", "offset", "size", "value"}`, and the checksum handling (section 5).

A route may carry its own `requires` / `excludes`; its effective lists are computed as section 6 says.

**Every route reaches the form in `scenario`.** A route belongs to a case only when it leaves the same
on-disk form, which the reader and checker treat the same way; a case has one `expected`. A route that leaves a different form is
fixed or dropped; the form it leaves becomes a case of its own only when it is a class by section 11, or an invariant by section 8.
When several writers or options reach the same form, each adds a route, not a case.

**A form a writer leaves only by a crash, a timing window or many repeats** is a case (a
`damage-interrupted` class when a writer can leave it), never `reader-only`, never an invariant because the checker repairs it. Its
default route is the field edit that writes the same bytes; the crash, timing or repeat route follows as a further route. The
further route names the cut point from a writer trace (after which write, before which), and the field edit equals the state at
that point. A torn sector or a media fault is not a writer state.

**A route that depends on the build host or on how a tool is built (a test build, a compile-time switch)** states the condition in `how` after the lead word `Host:` (for
example `Host: e2fsck's fs_proc_check must find ext4 (e2fsck/super.c:1252-1255)`), so environment setup can collect the conditions
by script. It is kept when Phase 2's standard build host (section 13) meets it, dropped when no standard host can.

**Actions go in `how`**: an ioctl, a mount, a mount during a tool run, a fault-injection variable that acts at one moment, a file
created. A setting goes in `requires` (section 6). A form that needs a feature another tool sets first names that tool in `how`. A
probe value, or a size that only makes the form fit a small image, goes in `how`, labelled as a choice.

**Every build is checked against the trace of its tool** (`traces/<tool>.md`, corpus-discover step 3b): its guards, defaults and
parameter rules for a writer route; the base layout and every layout rule for a field edit.

**`break`** (invariants) is one element or a list. An element is `{"base", "edits", "checksum",
"also_breaks", "how"}`, exact as a field-edit route, on a copy of `base`; the first is the default. Elements are different broken
states, not routes to one state: in a list, each element names in `exercises` the `expected` entries it exercises (a reader path
such as `read`, a checker problem such as `PR_1_BAD_I_SIZE`); each value is a path or problem of some `expected` entry. Two
elements that give different actions on one path each get an entry naming its `element` (section 3). `also_breaks` lists the other invariants the edit breaks (a stale
checksum is the usual one); a rule that no single edit can isolate keeps `also_breaks` and says why in `notes`. A second edit that
breaks another rule belongs to that rule's record. `how` states what the image must already hold for the edit to make sense (free
space, a count limit).

**The base of a field edit** (route or break) is a case in which the edited structure exists: a break that
needs more than its base takes a base that has the structure (an orphan-file case), rather than adding settings to the base or to
the invariant.

## 5. Field edits: references and checksums

**Offsets and sizes are exact** and pointed to a layout table or struct: Phase 2 cannot guess them. A multi-byte value a byte-fill
tool cannot write in one call needs one edit per byte, or a named-field edit. Every edit names its exact target in its base; a range
or a prose target ("data block N, N at least 2") is not an edit.

**Offsets are into the bytes as stored.** When a structure is stored compressed (for example metadata tables and
compressed data blocks), a field edit uses a base built with that structure stored uncompressed: the writer's options that
store each table uncompressed (the exact options come from its trace), named in the base case's
`options`, so the offsets stay exact. Re-encoding an edited block is not an edit: a re-compressed block changes size and moves every
later structure. Where the writer cannot store the structure uncompressed, the structure is reached only through writer routes, and
a break that needs it says so in `notes`. A break whose subject is the compressed stream itself (a damaged stream, a wrong
compressed-size field) edits the stored compressed bytes.

Metadata stored in blocks (blocks that each carry a header, also when uncompressed) is addressed as a stream. For
such a structure `offset` is into the metadata stream, the blocks' contents without their headers, and the locator names the stream
position. The builder maps a stream offset to the stored byte, and splits an edit that crosses a block header. An uncompressed base
exercises the reader's uncompressed path only; a broken structure behind decompression is reached by a writer route, or noted as a
gap.

**References.** A structure an allocator places (an xattr block, a quota-file block, a directory block) is
located by a reference, which is the normal spelling: `structure` says which block by a reference the builder resolves read-only on
the built base, and `offset` and `size` inside that structure stay exact.

- *Example:* `{"structure": "xattr block named by i_file_acl of inode 13", "field": "h_magic", "offset": 0, "size": 4, ...}`.
- The resolved number is in the build record's log, in the argv of the edit.
- The reference kinds are a closed list per format, so the builder implements each kind once. *Format-specific: in the catalog's
  `rules.md`* (for ext4: the block named by a field of an inode; the block mapping file offset `<n>` of inode `<n>`).

**Locators.** `catalog/<fs>/locators.tsv` has one row per structure an edit reaches, columns
`structure size locator kind pointer`: the structure's name, its size in bytes (empty when it varies), the expression over named
fields that finds it, and its reference kind. *Examples:* `inode table` found by "`bg_inode_table` of descriptor g"; `metadata
table` found by "`FileOffset` of the region entry with the metadata GUID". An edit's `structure` starts with a locator's name and
adds the instance (`inode table of group 3`); `offset` plus `size` stay inside the locator's `size`. *Lint:* checks both when the
file exists.

**Values.** An edit's `value` follows the format's edit-value notation (integers and byte order, byte strings, fills) and is an
expression of named fields of the base only where `rules.md` allows it. *Format-specific: in the catalog's `rules.md`* section 5.

**`checksum`** is always present on a field edit, route or break:

| Value | Meaning | Test |
|---|---|---|
| `recompute` | the edited structure's checksum is recomputed after the edit | the format's checksum of the structure matches after the edit |
| `leave-stale` | the checksum is left as it was | it no longer matches (list the checksum invariant in `also_breaks`) |
| `none` | the edited structure has no checksum on this base (no checksum feature, or none in the format) | the base has no checksum field for the structure |

The reason goes in `how`.

## 6. `requires`, `excludes`, `variants`

**Settings, actions and host conditions.** A **setting** is fixed for the whole image at
format or mount time, and two cases can want different values: a format option, a feature flag, an environment variable or a
configuration key a writer reads. It goes in `requires` or `excludes`. An **action** happens at one moment or to one object and goes
in `build.how` (section 4). A **host condition** goes in `how` after `Host:` (section 4). `requires` holds only settings the packer
must keep apart between cases; a plain read-write mount (`{"mount": "rw"}`) is not one.

**Entries.** Each entry is one of:

- a format option `{"option": "<tool>:<option>", "value": "<value>"}`, the key a row of `catalog/<fs>/keys.tsv` (columns
  `key tool kind pointer`, kind `option`, `env` or `config`; committed, made from the recipe lists at pre-flight). *Lint:* every key
  in `requires`, `excludes`, `variants` and a route's lists is a row, when the file exists;
- a mount option `{"mount": "<option>"}`;
- a case of the same catalog `{"case": "<CASE-ID>"}`.

Never free text, never another format's case. One token per entry, written as passed: a comma list splits
into one entry per token; an option argument or an environment value is `name=value`; a key matches on the part before `=`.

- *Example:* `{"option": "mkfs.ext4:env", "value": "MKE2FS_FIRST_META_BG=1"}`; `^sparse_super` and `^resize_inode` as two entries.
- An environment variable is spelled `<tool>:env` with the value `NAME=value`; a configuration key `<file>:<key>`
  (`mke2fs.conf:default_mntopts`). *Format-specific: in the catalog's `rules.md`* (the key mapping: which tools, which files).
- **Packer conflict rule.** Two `requires` entries conflict when they have the same key and the same name before `=` with another
  value or argument, or when one says `name` and the other `^name`. An `excludes` entry conflicts with a set option of the same key
  and the same whole token, or with any token of that key when its value is `*`.

**`requires`** lists only settings without which the form cannot arise; such a setting stays even when it is the tool's default
(the builder passes it explicitly). The case's own lists describe the default route. A route that reaches the form
another way (the feature set later by a tune tool, so off at creation) states its own lists, which enter the
effective lists below in place of the case's. Either-or is two routes, each with its own lists.

**`excludes`**: settings with which the form cannot arise; the packer never puts the case in a fixture that
sets one. The value `*` means any value, so `excludes` with `*` says "the option must be absent".

- *Example:* `"excludes": [{"option": "mkfs.ext4:-L", "value": "*"}]` (the form needs no label).

**Effective lists** are the route's own lists (else the case's) plus the effective lists of the default route
of its field-edit base, computed by script. A record writes only what its own route adds. The base in `build.base` replaces a
`{"case"}` entry for that base. Invariants carry no `requires`: a break takes its lists from its base.

**`variants`**: the values of one setting that must each appear in some fixture, so a
reader meets every value. Machine-readable:

- `{"setting": "<option key>", "values": ["<value>", ...]}`, the key spelled as in `requires`, each value one token. A mount option
  is `{"setting": "mount", "values": ["data=journal", "data=ordered"]}`, whole tokens; it matches a `{"mount"}` entry by the name
  before `=`. *Example:* INLINE-004 `{"setting": "mkfs.ext4:-I", "values": ["256", "512", "1024"]}`.
- A variant that is not a setting (a property no option chooses, such as the host's char signedness behind ext4's directory hash)
  stays prose under the key `prose`: `{"prose": "directory hash signedness", "values": ["signed", "unsigned"]}`. `pack.py` writes a
  prose value into a fixture's `variants` only when the value names a value of that fixture's configuration (`1024` where the
  format command has `-b 1024`); one that names none is left out, and `lint-fixture.py` reports a `variant` that names a size the
  configuration does not hold (`variant-config`).
- A variant that only points at other cases (a layout that EXT4-EXTENTS-005 and -023 build) is a cross-reference, not a choice
  this case makes: `{"see": "leaf layout under the root", "values": ["one leaf (this case)", "two or three leaves
  (EXT4-EXTENTS-005)"]}`. `pack.py` gives it no item. `lint-catalog.py` reports a `prose` variant whose every value names a case.
- **`requires` never lists a setting that `variants` varies.** Values that cannot give the form go in `excludes`; the value the
  default build uses is a labelled choice in `build.how`. *Example:* INLINE-004 `"requires": [{"option": "mkfs.ext4:-O", "value":
  "inline_data"}]`, `"excludes": [{"option": "mkfs.ext4:-I", "value": "128"}]`. *Lint:* a `requires` entry with the key of a
  variant's `setting` is reported; when all the variant's values share one name (`hash_alg=legacy`, `hash_alg=tea`; or `x` and
  `^x`), only a `requires` value with that name is.

## 7. `expected`: the words and their tests

A case's `expected` is `{"reader": "<word>", "checker": "<word>", "logical_effect": "<prose>"}`; an invariant's is lists of
entries (section 3). Write what the sources say the reference reader and checker do, or `unobserved` when they do not say; Phase 2
observes it (section 10). The words describe three runs only: the mount or attach, the read of the subject (and, for
an invariant with a `write` entry, that one write), and the checker's one repair run (section 10). A format with no checker leaves
`checker` out of a case's `expected`, as an invariant does; placement then reads the reader alone. Other paths (an online ioctl, the checker's no-change output) go in prose. When the result depends on a mount option, a volume setting or a reader's choice, say which in prose, or put the choice in
`reader_parameters`.

**Reader words**, with the test Phase 2 uses. The words are general; the entry point is the path
(`mount`, `attach` or `open` for the open step, `read`, `write`): an invariant's entry names it in `path`, a case's word is about
the format's open step and the read of the subject. *Format-specific: in the catalog's `rules.md`* section 3 (the open step's
command and the read: ext4 mount and file reads, VHDX attach and range reads).

| Word | Meaning | Test |
|---|---|---|
| `reads-as-valid` | the reader accepts the form and exposes it | the open step succeeds; reading the subject gives `logical_effect`; no warning or error in the kernel or event log about it (routine notices do not count, below) |
| `warn-continue` | the reader logs a warning or error about the form and otherwise reads as valid | as `reads-as-valid`, with that message in the log |
| `refuses` | the open step fails | the mount, attach or open command fails |
| `read-only-only` | only a read-only open is allowed | a read-write open fails or comes up read-only; a read-only open succeeds |
| `error-on-access` | the open succeeds, access to the object or range fails | reading the subject returns an error (EIO, EFSCORRUPTED, EFSBADCRC or the platform's) |
| `goes-read-only` | the reader switches the volume to read-only on meeting it | after the access the volume is read-only |
| `uses-redundant-copy` | the reader reads a second copy instead | reading succeeds with the content of the redundant copy |
| `hangs` | the open, or an access of the subject, does not come to an end | the call does not return: twice, each time alone in a boot, no sign of life at the same place within the limit, the second time with a longer limit and a quiet console; or it returns without end: a folder's list that goes round |
| `crashes` | the kernel crashes in the open or an access of the subject | an oops or a panic in the kernel log or on the console |
| `not-detected` | **invariants only**: the reader does not notice the break | the reader behaves as on the unbroken base |
| `unobserved` | the sources do not say | none; Phase 2's observation gives the word |

**`hangs` and `crashes` say what Linux does; no reader copies them.** A right reader refuses the volume, or returns an error for the
object, in bounded time. A test of the image asks for that, never for the word. The entry's prose says where (at the open, or at which access), and the kernel's
line or function. The manifest's `expect` (fixture.md section 3.1) says it so, with three of these words. Both are for broken forms: a case (a valid form) takes one only with the reason in its design's `accepted`.

**Checker words**: a checker word is the checker's verdict on its repair run (section 10)
plus the diff of the view (fixture.md section 4) before and after that run. The view before is the image's own; when the reader
cannot give one (the open step refused, the walk fails), it is the view of the field edit's base.

| Word | Meaning | Test (verdict; view) |
|---|---|---|
| `no-change` | clean verdict | `<clean result>`; writes made on a clean run, such as a log replay or the superblock's check fields, are named in `logical_effect` |
| `fix-no-loss` | fixes reported; nothing a reader exposes changes | `<fixed result>`; the view is the same |
| `fix-discards-data` | fixes reported; something a reader exposes changes or goes | `<fixed result>`; the view differs |
| `report-only` | a problem reported and left | `<problem-left result>` |
| `abort` | the run stops, or does not end within the limit | `<aborted result>`; a run ended by a signal, or stopped after 10 minutes (the design's `tool_limit`) |
| `not-detected` | **invariants only**: the checker does not notice the break | clean verdict on the broken image, and no message about the break |
| `unobserved` | the sources do not say | none; Phase 2's observation gives the word |

The results in angle brackets are the catalog's verdict mapping (below). *Example (ext4):* e2fsck exit 0 is clean, 1 fixed, 4 problem
left, 8 aborted. A format with no checker leaves `expected.checker` out, as the first paragraph of this section says.

- **The verdict decides, not the writes.** A repair run that replays a log and ends clean is `no-change`, the replay named in
  `logical_effect` (*example:* JOURNAL-042 `"checker": "no-change"`, effect "e2fsck replays tid 2 to its home blocks and ends with
  exit 0"). A message on a clean run is not `report-only`: an optimise offer or an informational line with a clean verdict is
  `no-change`, quoted in `logical_effect`. An image comparison cannot decide the word: a checker such as e2fsck rewrites the superblock at the end of every repair
  run.
- **"A reader exposes" means "the view records"**: content, names, sizes, timestamps, ownership, xattrs, and of the volume its label, UUID or volume ID and mount options.
  Recomputing derived values (usage counts, epoch bits, a link count set to the number of names that exist, none of them lost, the type in a folder's entry set to the inode's) or clearing state that holds nothing (an empty orphan file, a clean log) is
  `fix-no-loss`; a cleared entry whose name is lost (the inode reconnected under lost+found) or a changed date is
  `fix-discards-data`. Stored values outside the view (quota limits, grace times) are `fix-no-loss` unless the view records
  them.
- **Five edges of the words.** (1) An invariant's checker that names the break and repairs it, but ends clean, has the word of the repair
  (`fix-no-loss` or `fix-discards-data`), its result in `notes`: `not-detected` is for a checker that says nothing about the break. A case takes
  `no-change` there, as the verdict decides, and `logical_effect` names what was dropped. (2) A repair with a fixed verdict that drops a log
  with transactions to replay is `fix-discards-data`, also when the log of this image holds nothing that the view would show; dropping a log that was
  already clean is `fix-no-loss`. What replaying a log brings does not count: the view has it already. (3) A repair that sets back a value which
  the break's own edit changed, and which the view records (a flag, a size), makes the view differ: `fix-discards-data`. A change that the checker also makes
  to the same volume without the break, or for another case's form on the disk, does not count. (4) A warning about the volume's state (not cleanly unmounted) counts for a form
  that is that state or cannot be without it, and for no other form on the disk. (5) An object that the reader refused before the repair is compared
  with the one before the damage: reading again as it did then is no loss, so a break that the reader refuses can have the milder word. In what the reader did show, every
  difference counts but the derived values above, also a gain (a flag or a name that shows again); an object that only turns up under
  lost+found, and that no name showed before, is no loss.
- **Which word goes in which file.** In a case, silence is `reads-as-valid` / `no-change` and a logged warning with no other
  effect is `warn-continue`. A routine notice, one the reader also logs for a sound volume in a normal state (mounted, unmounted, a log
  replayed), is silence: a dirty log that replays normally is `reads-as-valid`. The format's plug-in lists its notices (corpus-build).
  `not-detected` is never used in a case. In an invariant, a program that misses the break is `not-detected`, never
  `reads-as-valid` or `no-change`: on an invariant the word tells a test that a stricter reader may refuse, while `reads-as-valid`
  on a case tells it that a reader must read the form. *Lint:* checks the word by file.
- The verdict mapping (which exit codes or results mean clean, fixed, problem left, aborted) and its edges are *format-specific: in
  the catalog's `rules.md`*. *Edge (ext4):* e2fsck exits 1 whenever VALID_FS was clear (`unix.c:2082-2083`), so two `s_state`
  variants of one state can take different words.
- **A closed reference reader**: a reader rule of the specification (a MUST or SHALL on what a reader does with
  the image) is what the sources say it does; it fills `expected`, `confidence: sourced`, for Phase 2 to observe. A SHOULD, a MAY or
  silence is `unobserved`, with the rule quoted in `notes`.
- **`logical_effect`** says what a correct reader should expose, in prose. Timestamps are stated raw, as stored.

## 8. Placement: where a form goes

| What the programs in scope do with the form | Where it goes |
|---|---|
| A reference or common writer produces it | a case, built by that writer. If the reference reader or checker refuses it, that is a lead for a narrower invariant the writer's form stays inside (section 3), never a second record of this state |
| A writer leaves it only by a crash, a timing window or many repeats | a case, default route a field edit (section 4) |
| A `foreign-creator` creates it and a reference writer maintains it | a case, `reader-only` for its creation, built from a starting file made by the foreign tool or a field edit |
| No writer produces it; the reference reader or checker refuses or repairs it | an invariant (corpus-invariants) |
| No writer produces it; the reference reader and checker both tolerate it | a case, `reader-only`, built by a field edit |
| Wrong, a duplicate, outside scope, or an operation | retired, with `retired_reason` and `moved_to` |

Retire a form only when no reader could meet it. "No writer produces it" is never a reason: decide by the table. A form only a
debugging tool makes counts as "no writer produces it" (section 9). Where the programs decide what is valid, a form the text forbids (a MUST or MUST NOT), with no writer, is
placed by what the reference reader or checker does, as the table says; the rule it breaks goes in `notes`.

**A specification that decides.** `rules.md` section 1 says whether the format's defining specification, with its extension documents, decides what is valid.
Where it does, its words take the place of the reader and the checker in the fourth and fifth rows, whether or not the format has a checker:

- What it forbids and no writer makes is an invariant, also when the reference reader or the checker accepts it.
- What it allows or leaves open is a case, `reader-only` and built by a field edit, also when one of them refuses it.
- What the programs do is still recorded, in `expected` and `notes`; "When the programs disagree" below does not apply.
- A rule that no document states is a record only when two programs of independent origin agree on it, or when the break makes a reader hang, crash or read
  outside the structure. What only one program does is its habit, not a rule.
- A form a writer in scope makes stays a case (first three rows), and `notes` name the sentence it breaks.

**Refuses or repairs, for the checker**: its repair run ends with any verdict other than clean, in whatever
pass. A line it prints or a change it makes while still ending clean (an optimise offer, an informational message, a replay) is
tolerated and quoted in `logical_effect`. Phase 2 decides from the verdict alone (*example:* CRYPT-992, a pass 2 fix with exit 1,
is an invariant; JOURNAL-2404, an optimise offer with exit 0, is a `reader-only` case with `"checker": "no-change"`).

**Refuses, for the reader**: any word of section 7 other than `reads-as-valid` and `warn-continue`, on the
open step or the read.

**When the programs disagree:**

- **The checker decides against the reader.** No writer produces the form, the reference reader accepts it, the checker refuses or
  repairs it: an invariant. The reader's leniency is a fact in `notes`, not a behaviour to test.
- **Failure further down the stack counts.** No writer produces the form and nothing in the format's own code checks it, but it can
  only fail below the format (a write past the end of the device): an invariant, by transitivity. Do not fetch more sources to prove
  the lower layer fails.
- **Tolerated by both means tolerated.** The reference reader and the checker both accept the form (a reserved bit both ignore, a
  field of another OS's layout, a size at the format's own limit): a case. A reader must accept it, as the reference reader does.
- **A limit of the host's API is not a refusal.** A system-call or library limit (a getxattr buffer cap) that stops a caller from
  reading a value the reference reader accepts on disk is not the reader refusing the form.
- **Reserved field groups follow the same split.** One record per field group, never per bit or value: a case where reader and
  checker ignore non-zero bytes, an invariant where either refuses or repairs them.
- **Spec-only formats** (no reference reader to observe). The spec's words stand in for the programs: "must be ignored" on read is tolerated (a case); "must be" with
  no read rule, and no writer that produces anything else, is an invariant.
- Stay strict: these readings place a form already in the catalog. They are not a reason to enumerate new forms.

## 9. Writers and their roles

`writers` in `sources.json` is a ranked set, with a role per entry:

| Role | What it is | What it decides |
|---|---|---|
| `reference-writer` | The format's own driver and official tools, and predecessor drivers of the same format (ext3 up to v4.3 for ext4). For a format with no origin (MBR), the most widely used writer | its forms are cases; its era is what `build.era` names |
| `common-writer` | A peer writer whose forms a reader will meet (another OS's driver, an independent formatter, the only writer of an extension) | its forms are cases; it never sets authority |
| `reference-reader` | The reader whose behaviour decides where a form nobody writes goes: the format's own driver, or for a read-only format the kernel reader | placement (section 8) |
| `foreign-creator` | A tool outside the format's own that creates a form a reference writer then maintains (`quotacheck` creating quota files the kernel updates) | the starting file of a `reader-only` case |

- An open secondary implementation (a Linux driver of a Windows format, libyal) is a useful pointer, never the authority.
- A debugging tool (debugfs, xfs_db, a format's repair shell) or a binary editor is never a writer, whichever command is used: it is a
  build method, like a field edit. A component a page merely mentions (a library, a parser) is not a writer.
- An environment variable or configuration file of a writer is a setting of it (section 6).
- **Entries.** One object per entry with keys `writer option role era pointer`, and optionally `via` (prose: how the writer reaches
  the format, for example through a library), `paths` (the writer's source paths) and `until` (the last release that has a
  predecessor writer): one per writer (empty `option`), plus an option row only where a form needs an older writer or an option from
  a specific era. `era` is coarse: the first release or format version that has it; formats without release tags use the on-disk
  format version (`format-version:4.0`). Every writer, a foreign creator included, has an `era` and a `pointer` to a pinned source,
  and its writes are traced like any writer's. Records spell writers as the list does.
- Outside open-source implementations the work is best effort: discover the cases, build the images, observe.
- *Format-specific: in the catalog's `rules.md`*: the writers, and which tools of the format are debugging tools.

## 10. What Phase 2 builds and observes

**Routes and breaks built:**

- the default route of every case, always;
- each further writer route once, to confirm it reaches the form (section 4); a route that does not is reported, not kept. A crash, timing or repeat route
  (section 4) is evidence: it is tried once where the host allows and kept whether or not it reproduces;
- every element of every `break`, since each is a different broken state.

The build record's log shows the route used for each case.

**Runs observed**, on a copy of the fixture (or of the scratch image) each:

1. **The reader:** mount or attach, read the subject, with the case's `reader_parameters` and `lookup` vectors; for an invariant
   with a `write` entry, one write that reaches the check, named in the break's `how`, on a read-write mount.
2. **The checker:** one repair run (the check run, for a checker that cannot repair), with the command line pinned per format (*format-specific: in the catalog's `rules.md`*; ext4
   `e2fsck -f -y`), recording its verdict and its output.
3. **The view** of the image before and after that repair run, for the checker word (section 7); before, the field edit's
   base's view when the reader cannot give the image's own.

The observation is kept in the fixture's observation and view (fixture.md section 7), not in the record. Every word of
section 7 is decided from these runs alone. In a packed fixture one reader run and one checker run serve all its cases, so a word
that differs from Phase 1's is decided on an isolated scratch fixture before it is concluded (corpus-build section 3).

**Fixtures built per case.** `prove.py` runs compare and writes a merge unit with each proven case's `status: proven`,
`confidence: observed`, `trigger`, `proof`, `producible_by` and `expected.observed`; `merge.py` brings it in. A case carries
`proven` only through that path.

## 11. The variation table

`catalog/<fs>/variation.tsv` is the completeness table (corpus-discover step 5), columns `object dimension class kind basis ids`.

- **Objects.** One section per object a reader resolves, not per struct. An object's first rows name its member structs (dimension
  `members`, the structs comma-separated in `class`, kind `n/a`). Every struct of the on-disk lists belongs to exactly one object. An object with no struct of its own (its fields live in other objects' structs) has `class` `-` and says in `basis` where they live.
  *Format-specific: in the catalog's `rules.md`* (the objects and the granularity).
- **Dimensions.** Every object has rows for each slug below: its classes, or one `n/a` row whose basis gives the reason ("not
  considered" is not a reason).
- **Boundaries.** A boundary is where the representation changes, a field width or stated limit is reached, or the reference reader
  branches. Both sides of each boundary get a class; the far side of a maximum is an invariant of kind `out-of-limit`.
- **Classes.** Each dimension with classes has exactly one class starting `typical:`. Classes are per dimension (a sum), not a
  product; a combination gets its own class only where one dimension's representation changes another dimension's limit (the maximum
  entries of an inline, a linear and a hashed directory differ).
- `kind`: `case`, `invariant`, `out-of-limit` or `n/a`. `basis`: the pointer or writer that defines the class, or `none: treated as
  corruption` for a variant no source documents (the limit at the top of the conventions). `ids`: comma-separated; a class with no ID
  yet gets a new stub.

| Slug | What varies |
|---|---|
| `length-count` | 0, 1, typical, the stated maximum; where a value spills into another block or representation |
| `encoding-case` | character set, invalid bytes, case and normalisation, code pages (with `lookup` vectors where matching is the point) |
| `representation` | the same data stored another way: linear, hashed or inline; resident or non-resident; device geometry that moves it |
| `nesting-depth` | tree depth 1, 2 and the maximum; chains of parents (a missing or partial middle, a cycle) |
| `ordering` | sorted and unsorted entries, out-of-order log records, a ring that wraps |
| `holes-sparse` | holes at the start, middle and end, all hole, unwritten regions |
| `version-feature` | each layout-changing feature or format version on and off; each pair that shares a field or space |
| `redundancy` | copies that agree, disagree, or one bad copy |
| `damage-interrupted` | damaged fields, failed checksums, interrupted operations, a dirty log |

**Worked example: part of the ext4 directory** (illustrative: check against sources before copying any row).

| object | dimension | class | kind | basis | ids |
|---|---|---|---|---|---|
| directory | members | ext4_dir_entry_2, ext4_dir_entry, dx_root, dx_node, dx_entry | n/a | struct anchors | |
| directory | length-count | empty: `.` and `..` only | case | ext4 driver | EXT4-DIR-001 |
| directory | length-count | typical: entries fit one block | case | ext4 driver | EXT4-DIR-002 |
| directory | length-count | inline, entries spill into the system.data xattr | case | fs/ext4/inline.c | EXT4-DIR-023 |
| directory | nesting-depth | typical: no index level | case | ext4 driver | EXT4-DIR-002 |
| directory | nesting-depth | htree, three levels (largedir) | case | mke2fs -O largedir | EXT4-HTREE-005 |
| directory | nesting-depth | indirect_levels past the maximum for the feature set | out-of-limit | fs/ext4/namei.c dx_probe | EXT4-INV-DIR-011 |
| directory | version-feature | hash legacy, half_md4 or tea, signed or unsigned (`variants`) | case | fs/ext4/hash.c ext4fs_dirhash | EXT4-HTREE-025 |
| directory | redundancy | n/a | n/a | a directory has no second copy | |
| directory | damage-interrupted | rec_len past the block end | invariant | fs/ext4/dir.c __ext4_check_dir_entry | EXT4-INV-DIR-007 |

## 12. Pre-flight: the known questions

Before the pilot (corpus-discover step 2c), the orchestrator answers each question for the new format from the sources, or puts it
to the user with the scope questions, and writes the answer into the `rules.md` section named:

1. **The checker.** Is there one? Its repair command line, the exit code of that command on a sound volume, and the mapping of its verdicts (exit codes or results) to clean, fixed,
   problem left and aborted, with known edges (sections 7 and 10; `rules.md` section 3).
2. **The log.** Is there a journal or log? What does a replay by the reader and by the checker count as (section 7; `rules.md` section 3)?
3. **The writers.** Which tools are reference writers, common writers, foreign creators, debugging tools (never writers), and the
   reference reader (section 9; `rules.md` section 2)?
4. **Reference kinds and edit values.** Which allocator-placed structures field edits must reach, the closed list of reference
   kinds that locate them, and `locators.tsv`; the edit-value notation (integers and byte order, byte strings, fills) and whether a
   value may be an expression of named fields of the base (section 5; `rules.md` section 5).
5. **Key spelling.** The option keys of each tool, the environment and configuration keys and the tool each belongs to, and which
   of them are settings rather than actions, written to `keys.tsv` (section 6; `rules.md` section 4).
6. **The standard build host.** The one pinned environment Phase 2 builds and observes on (OS, kernel or driver version, tool
   versions, loaded modules), named in `sources.json` `environment`, against which `Host:` conditions are judged; a record that
   deviates says so after `Host:` (section 4; `rules.md` section 4). A person may set it up once so the
   unit's account runs the reader and checker without prompts. For a closed writer, a script unit builds each default base
   there and dumps its structure offsets into `traces/base-<writer>.md`, marked observed; reader and checker behaviour
   stays for Phase 2.
7. **Objects and granularity.** The objects of the variation table and what one case is (section 11; `rules.md` section 6).
8. **Compressed structures.** Which structures are stored compressed, and can the writer store each uncompressed (section 5;
   `rules.md` section 5). A format with none skips it.
9. **Authority and reader.** Does a specification decide what is valid (section 8; `rules.md` section 1)? When the authority (a vendor specification) and the reference reader (the Linux driver) disagree, the order of truth decides (conventions.md
   section 5): the authority's answer is right, `expected` records what the reference reader does, `notes` name the difference and `expect.tsv` corrects the listing.

## 13. Format-specific: what the catalog's `rules.md` fills in

From [rules-template.md](rules-template.md): the run facts and the record-format version; the scope exceptions; the writers and
debugging tools (section 9); the checker, its repair command and its verdict mapping (sections 7 and 10); the key mapping and the
standard build host (sections 4 and 6); the reference kinds, and which structures are stored compressed and whether the writer can
store them uncompressed (section 5); the objects and granularity (section 11); and the format's
own rulings. Nothing in this file is repeated there.
