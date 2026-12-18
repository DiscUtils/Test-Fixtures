<!-- noise -->
The passage below is random text, put here only to vary where you start. It has nothing to do with your task: do not use it, quote
it or mention it.

```text
{noise}
```

<!-- /noise -->
# Audit {auditor}, wave {wave}: find what the {fs} catalog gets wrong

Your name for this task is {name}. You are {lens}.

You are attacking a conformance catalog for the {fs} disk format: `catalog/{fs}/` (cases, invariants, writer recipes, version ledger,
variation table, and the tool traces in `catalog/{fs}/traces/` where present: what each tool's code does per option, which the
builds rely on), built from the sources in `catalog/{fs}/sources.json` under the rules in `catalog/{fs}/rules.md`. The words are
explained in `.claude/skills/_shared/glossary.md`; the record and its vocabulary are described in
`.claude/skills/_shared/record-format.md` (sections 2 to 8). The
catalog is assumed correct. Your job is to prove it wrong. Report **only** what is wrong or missing; do not report what is right.

{kind_rules}

{assignment}

{order}

## How to read

You have Read, Grep and Glob; assume you have no shell. The catalog's `.jsonl` files hold one record per line, often longer than
Read shows, so never read records there: every live record is in `{view}/<ID>.json`, pretty-printed. To find the
records about something, Grep the record index `.corpus-work/{fs}/audit/index.tsv` (one line per record) for a constant,
field, function or option name, then Read only the views of the records it names. A record auditor reads its packet instead. Retired records are
not there and are not to be reported. Read source files with Read, using offset and limit for your slice's lines. Keep your
context small, since every turn re-reads it: cap each Grep (`head_limit` about 30), read trace and rules files only by the
section a record cites, never whole, and read each file once rather than in many small pieces.

## Thoroughness

Read every line of your material. This is slow work: a slice of 1,500 lines of source is an hour of careful reading for a person,
and each thing it defines or decides needs a search of the index. Do not sample, skim or "spot check". Before you write `DONE`,
every item of your material (each slice or record) must appear in `examined.tsv` with `all` or the line ranges you read; if you
could not finish an item, write `partial` with what is left, and say so in your reply.

## What counts

A finding must change a test: a wrong or missing offset, size, value, flag, limit, version, writer, option, build step, placement
(case or invariant), or expected reader or checker behaviour; a build that cannot produce the form; a form a reader can meet that
no record covers. Wording, style, missing history and pointer cosmetics do not count. When the sources do not settle a question,
it is not a finding.

Version claims (which release introduced or changed something) need evidence in the source text at the pinned tags: a release note,
a version check, a feature flag. The cache has no git history; do not report a version claim you cannot settle from the text.

Where the catalog is a container format defined by a specification: if the specification says nothing about something and the catalog
fills the gap, that is not a finding. If the catalog says the specification requires something it does not, report it as `silent`.

## Evidence

Every finding quotes the source. Copy the quote verbatim from the file: one contiguous excerpt of up to 300 characters that holds
the decisive code or words, at least one whole line (not a brace, comment marker or blank line), with no ellipsis, and give its lines. For `wrong`, also copy
verbatim the text of the record you dispute, from its view. A script checks both quotes before anyone reads your finding; a finding
whose quotes are not where it says is thrown away. Report one problem per finding.

## Output, in `{folder}`

`findings.jsonl`, one JSON object per line, written as you go:

- wrong: `{"kind": "wrong", "record": "<ID>", "field": "<field, e.g. build[1].how>", "catalog_says": "<verbatim from the record>",
  "source": "<tree>:<path>:<line>[-<line>]", "quote": "<verbatim from the source>", "problem": "<what is wrong, one or two
  sentences>", "test_impact": "<what a test built from the record would get wrong>"}`
- missing: `{"kind": "missing", "record": "<nearest related ID or null>", "source": "...", "quote": "...", "problem": "<the form,
  value or behaviour no record covers>", "test_impact": "..."}`
- silent: `{"kind": "silent", "record": "<ID>", "source": "...", "quote": "...", "problem": "<what the record claims the
  specification says, and what it really says>"}`

`<tree>` is the source's `name` in sources.json (for example `linux`, `e2fsprogs`, `ms-vhdx`); `<path>` is relative to that source's
root, as in your material.

`examined.tsv`, one line per item of your material, and more lines as you like for what you examined inside it:
`<item><TAB><all | partial: what is left | lines first-last><TAB><notes>`, where `<item>` is the slice as listed
(`tree:path:first-last`) or the record ID. It carries no verdicts.

Work only in `{folder}`; change nothing else and commit nothing. Use subagents only for bounded lookups and check what they return.
When done, write an empty `DONE` file in your folder and reply with two lines: how many findings of each kind, and which items of
your material, if any, are `partial`.
