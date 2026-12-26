---
name: corpus-consume
description: Phase 3 of the disk format conformance corpus - test a parser (DiscUtils first) against the corpus fixtures and their views. Use this when asked to write conformance, regression, golden-file or Verify-style snapshot tests for a filesystem reader against these fixtures, to compare a parser's output with a manifest, to triage differences between a parser and the manifest, to maintain a known-deviations list, to check images a parser wrote against the real driver, or to use the corpus as fuzzing seeds.
---

# Consume: test a parser against the corpus

Phases 1 and 2 know nothing about any parser. This is the only phase where one appears. The work happens in the parser's
repository; this repository only supplies fixtures (`.claude/skills/_shared/fixture.md`).

For DiscUtils, read its `AGENTS.md`, `CONTRIBUTING.md`, `IMPLEMENTATION_GUIDELINES.md` (section 8) and `BUILD.md` first. Its rules on
test evidence apply to everything below, and the "what upstream expects" list at the end summarises the ones most easily missed.

## Workers

You are the orchestrator; the roles are in this repository's `.claude/skills/_shared/conventions.md`, section 0.

| Unit | Worker does | Model tier |
|---|---|---|
| The dumper (section 1) | writes and tests the helper | mid |
| Conformance tests (section 2) | one worker per filesystem | mid |
| Triage (section 3) | one worker per fixture's diff | mid |
| Beyond a full walk (section 5) | one worker per filesystem | mid |
| Write path (section 7) | one worker per filesystem | mid |

You keep the deviations file's rules, collect triage results, and put suspected parser bugs to a person. You do not read diffs or
write tests yourself.

## 1. One dumper

Write a single test helper that opens an image with the parser, enumerates the filesystem completely, and emits what it finds in the
view line schema (fixture.md section 4; the schema is `schemas/fixture-view-line-3.schema.json`). Every test below builds on it. The
fields to emit, as the view has them:

- `mode_octal` is the mode as an octal string with the file type bits included (`"0120777"`), where the format has modes.
- `content` is `{sha256, holes}`: the holes as the reader reports them, and the SHA-256 of the data ranges only (the bytes of
  `[0, size)` outside `holes`, concatenated in offset order; holes are neither read nor hashed; `_shared/fixture.md`). A test
  hashes the same ranges, never the whole file. File content
  made by the corpus's generator (`tools/corpus/common/content.py`) is seeded by the slug of the fixture that made the image (a
  shared image's owner), so any byte range can be regenerated and compared with `content.sha256`.
  Where `content` has `ranges`, they say what every byte is (generated content with its stream, seed and identity; zero; other data; undefined).
  Compare the bytes with them: `content.py check FILE --view VIEW --path PATH`, or the same in the test. `undefined` bytes are neither compared nor hashed, and a
  range without `stream` is stream 1. A range's `at` is the generator's offset of its first byte (moved or cloned data); without it, that is the range's own `offset`.
- `name_raw` is the last component's bytes in hex, present only for a name that is not valid UTF-8; `target_raw` and the
  volume's `label_raw` are the same for a symlink target and the label. Compare the bytes where they are present: the text is for display.

Open the image with the `reader_parameters` its cases name (code page, view preference), and run each case's `lookup` vectors
through the parser's name lookup; a lookup that opens a different object, or opens a name meant to be absent, is a difference like any
other.

Emit only what the parser actually reports. Where it has no way to expose a field, emit "not captured" for that field, not a guess.

## 2. Conformance: parser against manifest

Compare the dumper's output with `<slug>.view.jsonl`. This answers whether the parser is on par with the original filesystem.

**The manifest's `expect` drives the loop**: read `docs/using-the-sets.md` first, which has the loop, what is compared, and what an error on an object means.
One test per fixture: open or refuse as `open` says; compare the listing; give each difference to the entries whose `paths` cover it most closely,
else to those with `volume`; let `lenient` decide where the parser reads on past a fault.
Say once whether the parser is meant to be strict: then the test passes `strict=True`. The failure message has the fixture, the case ID and the entry's `mistake`:

```
xfs-4k-inv-attr-046-0 XFS-INV-ATTR-046: opens; a right reader refuses it
    mistake: [without log.attri] does not make this check: /f has an attribute user.abcd that is not its own
```

Port `judge` of `tools/corpus/common/expect.py`, not only its idea, and its tests with it. Do not branch on `mistake`, `proven` or the prose; `proven: false` is no reason to skip
a test. A difference that belongs to no entry is a real one: it names the fixture alone. A refused volume without `lenient` that the parser opens is a parser bug, not a
better parser, unless the case is a valid form: then ask for the answer in `expect.tsv` (triage, "Oracle problem").

A parser will not match on day one. Record known differences in a checked-in deviations file, per fixture, each with a reason and, where
it can be tied to one, the case ID:

```json
{"fixture": "ext4-4k-kitchen", "path": "*", "field": "xattrs", "case": "EXT4-XATTR-*", "reason": "extended attributes not exposed"}
```

- A difference listed in the file passes.
- A difference not listed fails the test.
- An entry that no longer matches any difference also fails, so the file can only shrink.

That file is the parity backlog. Do not add an entry to make a failing test pass without first working out what kind of difference it
is (next section).

The view shows the volume after a replay of its log. A parser that does not replay logs fails the fixtures whose log changes something: that is the right
verdict, and a deviation entry. A `<slug>-unlocked` fixture shares its original's
image: a parser that supports encryption is compared with the unlocked view after loading the keys of `<slug>.keys.json` (throwaway
keys made from the slug), and with the original's view without them.

## 3. Triage a difference

Each difference is one of four things. Decide which before touching the deviations file:

| Kind | Sign | Action |
|---|---|---|
| Parser bug | Both oracles agree with each other and disagree with the parser | Deviation entry marked as a bug; report it |
| Parser gap | The parser has no way to expose the field | Deviation entry marked as unsupported |
| Oracle problem | The view and the dump disagree, or a view value is implausible | Back to `corpus-build` for that fixture; no deviation entry |
| Schema gap | The parser reports something the schema cannot express | Raise it; the schema grows |

Use the dump, the fixture's tally and the case's notes to explain a parser bug: knowing that the object is, say, a fast symlink with
an xattr block usually points straight at the faulty assumption. A person confirms before a difference is filed as a parser bug.

## 4. Snapshots: parser against its earlier self

Store the dumper's full output, including anything beyond the view, as a snapshot, and require later runs to match. This catches a
refactor that invents or loses something.

Keep the two kinds apart in what you claim for them. Conformance compares the parser with the truth. A snapshot compares it with its
earlier self and would faithfully preserve an existing bug. Snapshots are supplementary evidence, never proof of correctness.

## 5. Beyond a full walk

Enumeration plus sequential reads leaves code paths untouched. Also test:

- opening objects directly by path, without listing the parent
- random-access reads at seeded offsets, across extent boundaries and into holes, checked against the deterministic content function
  (seeded by the slug of the fixture that made the image)
- reads at and past end of file, and zero-length reads
- every name form the manifest gives for an object (long, short, each hardlink)
- synchronous and asynchronous paths with the same scenarios, where the parser has both

## 6. Coverage, as a gap finder only

Measure the parser's code coverage while running the corpus. A branch no image reaches is dead code or a missing case; report the
second kind so it goes back to `corpus-discover`. Do not use coverage to remove images: an image the parser ignores today is the one
that shows a feature it lacks.

## 7. The write path

For a parser that also writes, run the pipeline in reverse:

1. the parser creates an image and writes a known set of objects
2. the filesystem's own checker validates it in no-change mode
3. the origin driver loads a copy and the format's observe script (`corpus-build` section 3) writes its view
4. compare that description with what the parser was asked to write

Step 2 runs anywhere the format tools are installed. Step 3 needs the origin driver, so make it an optional test that skips cleanly
when the driver is unavailable.

## 8. Fuzzing seeds

Valid images that exercise every feature are good seeds for a mutation fuzzer. The invariant is safe failure: for any input the parser
returns or throws an expected exception type, and never hangs, exhausts memory or overflows the stack. With metadata checksums on,
most mutations are rejected at the first check, so recompute checksums after mutating or seed from images built without them. Prefer
the small fixtures (the topic and gap fixtures): fuzzers work faster on small inputs.

## What upstream DiscUtils expects of such tests

- tests through the generic APIs and format detection as well as format-specific paths
- all test target frameworks, not only the newest; check that any snapshot library used supports the oldest one
- an unconfigured dataset may skip, but a configured dataset with a listed file missing must fail
- negative tests: truncated, malformed and unsupported images fail cleanly
- reference images are opened read-only; anything that mutates works on a private copy
- report which tests actually ran, on which frameworks and platforms, and what was skipped

A fixture set is checked with `tools/corpus/common/verify-manifest.py` (size first, then SHA-256) before any test relies on it;
the images are in the image store, not in git.

## Report

Finish with: fixtures tested, differences by kind, the deviations file's length before and after, and any case suggested back to
`corpus-discover`.
