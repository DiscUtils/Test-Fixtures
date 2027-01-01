# Kind: trace (step 3; run in step 5)

What a tool writes and what a reader does, from the code, before records are written: a build or an answer written without its trace is mostly written again. Three parts. No
packet: search first, read by range. At most 45 turns.

## Output of parts tool and reader
`catalog/<fs>/traces/<name>.md`, the name from the brief, written there directly. One `##` heading per option, operation, base or check, named by its key (`## mkfs.x:-F`, `## base:
mkfs.x -F 12, 1440 KiB`, `## check: name checksum`), because `packets.py --traces` hands each record only the sections it names. Every claim has a pointer. What the code does not
settle is `unobserved`, never guessed; what comes from a closed tool's documents is `documented`. The step has `"output": "none"`.

**Brief supplies:** the tool or reader, the options, operations, bases or checks, the tag (an older one for an `older:` era; a tag that cannot be fetched: `unobserved`), the name.

## Part tool
Under each heading, as it applies:
- the functions from the option to the write that puts the value on disk, not to a setter in memory; follow helpers outside `paths`;
- every **guard** (refusal, early return, silent skip, fallback, clamp) and its condition; every **default** and where it comes from; which options combine and which are refused;
- **what is written**: structures, fields, values, sizes, layout, file length; at run time also thresholds, preallocation, what is logged and in which order writes reach the disk.
  `causes.md` is made from that order;
- **base layouts**: for every base that an edit starts from, each structure with offset, size and checksum, and the file length. A base has a named writer and options; "a fresh
  image" is none. When its only writer is closed and no dump exists, take an open writer's base, or locate by a reference kind, never by a literal offset.

## Part reader
Branch by branch: each check, refusal, fallback, repair and choice, its condition, what the reader then does (refuses, warns, skips the entry, gives an error on access, repairs),
and the build or mount options that change it. The checker is traced too: it is a reader of structures and shows what it repairs.
- Mark where the reader accepts **more** than the defining text says, and what meaning it gives; each such place is a candidate for a valid case.
- Mark loops without a limit, sizes taken unchecked and pointers followed unchecked: these are candidates for guards.
- For a closed reader the trace is the specification's reader rules and every outcome the vendor documents.

**Check (tool, reader):** every item of the brief has its section, or a line that the code has no such thing. **Counts:** sections, `unobserved` claims.

## Part run: each writer's command lines, once
A script unit per writer after the last wave of step 5, so that a refused line is known before a disk is designed. **Brief supplies:** the writer, its pinned build and scratch
folder (run-facts, "Tools"), whether the build VM may be used, whether to run the checker on a sound volume.

1. `run-<writer>.py` in your folder takes every route in `cases.jsonl` that uses this writer, and each value of `variants`, and makes the command from `how`, `options`, `requires`,
   and the sizes the record states. A line that cannot be made complete is `not-runnable` with what is missing; never invent a value, except one that the record calls free.
2. Run each on sparse files in the scratch folder, without root or mount, and delete them afterwards. A line that needs a mount is `needs-mount`, unless the brief gives the VM.
3. Where the command alone makes the form, look at it with the format's dump tool of the same build: `ok`, `differs: <what>` or `unchecked: <why>`.
4. Compare the trace's base sections (offsets, sizes, the smallest size accepted and one below it) with what the tool wrote.

Correct nothing; refusals and differences go to fix units. **Output:** `results.tsv` (`id route command exit first_error_line form`; `exit` a number, `needs-mount` or
`not-runnable`), `trace-differences.tsv` (`section trace_says seen`), the tool's version in `log.md`. **Check:** every route of the writer has a line; the scratch folder is empty.
**Counts:** run, refused, needs-mount, not-runnable, forms ok and different, trace differences, the checker's exit code.
