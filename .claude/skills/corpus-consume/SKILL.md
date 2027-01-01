---
name: corpus-consume
description: Phase 3 of the disk format conformance corpus - test a parser (DiscUtils first) against the corpus fixtures and their views. Use this when asked to write conformance, regression, golden-file or Verify-style snapshot tests for a filesystem reader against these fixtures, to compare a parser's output with a manifest, to triage differences between a parser and the manifest, to maintain a known-deviations list, to check images a parser wrote against the real driver, or to use the corpus as fuzzing seeds.
---

# Consume: test a parser against the corpus

The only phase in which a parser appears. The work happens in the parser's repository; this repository only supplies fixtures (`.claude/skills/_shared/fixture.md`). For DiscUtils,
read its `AGENTS.md`, `CONTRIBUTING.md`, `IMPLEMENTATION_GUIDELINES.md` (section 8) and `BUILD.md` first: its rules on test evidence apply to everything below.

You are the orchestrator (roles: `_shared/conventions.md` section 0): you keep the deviations file's rules, collect triage results and put suspected parser bugs to a person; you do
not read diffs or write tests. Mid-tier workers: one for the dumper; one per filesystem for conformance tests, section 5 and section 7; one per fixture's diff for triage.

## 1. One dumper

One test helper opens an image with the parser, enumerates the filesystem completely and emits what it finds in the view line schema (fixture.md section 4;
`schemas/fixture-view-line-3.schema.json`). Every test below builds on it. Emit only what the parser reports; a field it cannot expose is "not captured", not a guess.

- `mode_octal` is the mode as an octal string with the file type bits (`"0120777"`), where the format has modes.
- `content` is `{sha256, holes}`: the holes as the reader reports them, and the SHA-256 of the data ranges only (the bytes of `[0, size)` outside `holes`, in offset order; holes
  are neither read nor hashed). A test hashes the same ranges, never the whole file. Where `content.ranges` is there it says what every byte is: check the bytes with
  `tools/corpus/common/content.py check FILE --view VIEW --path PATH`, or the same in the test (fixture.md section 4: generator, seed, `undefined` ranges).
- `name_raw`, `target_raw` and the volume's `label_raw` (hex) are present only where the bytes are not valid UTF-8: compare them then; the text is for display.

Open the image with the `reader_parameters` its cases name (code page, view preference), and run each case's `lookup` vectors through the parser's name lookup: a lookup that opens
a different object, or opens a name meant to be absent, is a difference like any other.

## 2. Conformance: parser against manifest

Compare the dumper's output with `<slug>.view.jsonl`: is the parser on par with the original filesystem?

**The manifest's `expect` drives the loop.** Read `docs/using-the-sets.md` first: it has the loop, what is compared, and what an error on an object means. One test per fixture. Say
once whether the parser is meant to be strict: then the test passes `strict=True`. Port `expect.judge` (`tools/corpus/common/expect.py`), not only its idea, and its tests with it.
The failure message has the fixture, the case ID and the entry's `mistake`:

```
xfs-dmg-attr-046 XFS-DMG-ATTR-046: opens; a right reader refuses it
    mistake: does not check the attribute block: /f has an attribute user.abcd that is not its own
```

- The second word of a case ID is its class: `VAL` is a valid form, `DMG`, `GRD` and `CHK` are broken disks (case-rules.md, "Names").
- Do not branch on `mistake`, `proven` or the prose; `proven: false` is no reason to skip a test.
- A broken disk has a time and memory limit (fixture.md section 3): a parser that hangs, crashes or passes it fails.
- A difference that belongs to no entry is a real one: it names the fixture alone.
- A refused volume without `lenient` that the parser opens is a parser bug, not a better parser, unless the case is a valid form: then ask for the answer in `expect.tsv` (section
  3, "Oracle problem").

A parser will not match on day one. Record known differences in a checked-in deviations file, per fixture, each with a reason and, where possible, the case ID:

```json
{"fixture": "ext4-val-4k-kitchen", "path": "*", "field": "xattrs", "case": "EXT4-VAL-XATTR-*", "reason": "extended attributes not exposed"}
```

A listed difference passes; an unlisted one fails the test; an entry that no longer matches any difference also fails, so the file can only shrink. It is the parity backlog: do not
add an entry to make a test pass without first working out what kind of difference it is (section 3).

The view shows the volume after a replay of its log: a parser that does not replay logs fails the fixtures whose log changes something, which is the right verdict and a deviation
entry. A `<slug>-unlocked` fixture shares its original's image: a parser that supports encryption is compared with the unlocked view after loading the keys of `<slug>.keys.json`
(throwaway keys), and with the original's view without them.

## 3. Triage a difference

Decide which of four it is before touching the deviations file:

| Kind | Sign | Action |
|---|---|---|
| Parser bug | Both oracles agree with each other and disagree with the parser | Deviation entry marked as a bug; report it |
| Parser gap | The parser has no way to expose the field | Deviation entry marked as unsupported |
| Oracle problem | The view and the dump disagree, or a view value is implausible | Back to `corpus-build` for that fixture; no deviation entry |
| Schema gap | The parser reports something the schema cannot express | Raise it; the schema grows |

Use the dump, the fixture's tally and the case's notes to explain a parser bug: knowing that the object is, say, a fast symlink with an xattr block usually points at the faulty
assumption. A person confirms before a difference is filed as a parser bug.

## 4. Snapshots: parser against its earlier self

Store the dumper's full output, including anything beyond the view, as a snapshot, and require later runs to match: it catches a refactor that invents or loses something. A
snapshot would faithfully preserve an existing bug, so it is supplementary evidence, never proof of correctness.

## 5. Beyond a full walk

Enumeration plus sequential reads leaves code paths untouched. Also test: opening objects directly by path, without listing the parent; random-access reads at seeded offsets,
across extent boundaries and into holes, checked against the content generator; reads at and past end of file, and zero-length reads; every name form the manifest gives for an
object (long, short, each hardlink); synchronous and asynchronous paths with the same scenarios, where the parser has both.

## 6. Coverage, as a gap finder only

Measure the parser's code coverage while running the corpus. A branch no image reaches is dead code or a missing case; report the second kind to `corpus-discover`. Do not use
coverage to remove images: an image the parser ignores today is the one that shows a feature it lacks.

## 7. The write path

For a parser that also writes, run the pipeline in reverse: (1) the parser creates an image and writes a known set of objects; (2) the filesystem's own checker validates it in
no-change mode; (3) the origin driver loads a copy and the format's observe script (`corpus-build`) writes its view; (4) compare that view with what the parser was asked to write.
The least test of a writer reads back what it wrote; the tally of its output fills the write mark of the checklist. Step 2 runs wherever the format tools are installed. Step 3
needs the origin driver: make it an optional test that skips cleanly without it.

## 8. Fuzzing seeds

Valid images that exercise many features are good seeds for a mutation fuzzer; prefer the small ones. The invariant is safe failure: for any input the parser returns or throws an
expected exception type, and never hangs, exhausts memory or overflows the stack. With metadata checksums on, most mutations are rejected at the first check, so recompute checksums
after mutating or seed from images built without them.

## What upstream DiscUtils expects of such tests

- tests through the generic APIs and format detection as well as format-specific paths; negative tests: truncated, malformed and unsupported images fail cleanly
- all test target frameworks, not only the newest; check that any snapshot library used supports the oldest one
- an unconfigured dataset may skip, but a configured dataset with a listed file missing must fail
- reference images are opened read-only; anything that mutates works on a private copy
- report which tests actually ran, on which frameworks and platforms, and what was skipped

Check a fixture set with `tools/corpus/common/verify-manifest.py` (size first, then SHA-256) before any test relies on it; the images are in the image store, not in git.

Finish with a report: fixtures tested, differences by kind, the deviations file's length before and after, and any case suggested back to `corpus-discover`.
