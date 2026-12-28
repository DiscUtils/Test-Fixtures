# Kind: run

Implements corpus-discover step 4a, "Run the writers' command lines". One script unit per writer: every complete command line of the
live records runs once at the pinned release, so that a refused line is known before the audit. Common rules: corpus-unit.

**Brief supplies:** the writer, where its pinned build is (run-facts, "Tools"), the scratch folder, and whether the build VM may be used for lines
that need a mount. **Packet:** none. Inputs: `catalog/<fs>/cases.jsonl` (and `invariants.jsonl` once elaborated), the writer's trace.

## Method

1. Write `run-<writer>.py` in your folder. It takes each route (default, further, and each value of `variants`) that runs this writer,
   whoever the route's `writer` is, and makes the command from `how`, `options` and `requires`, with the devices and sizes the record states.
2. It runs each line on sparse files in the scratch folder, no root and no mount, and deletes them after the line. A line that needs a mount
   is `needs-mount`, unless the brief gives the VM. A line that cannot be made complete is `not-runnable` with what the record lacks; never
   invent a value, except one the record calls free.
3. Where the form is there after the command alone, check it with the format's dump tool of the same build: `ok`, `differs: <what>`,
   or `unchecked: <why>`.
4. Compare the numbers of the trace's base sections (offsets, sizes, the smallest size accepted and one below it) with what the tool writes.
5. The brief may add the checker: its repair command on a fresh, sound volume, and the exit code.

Correct nothing: refused lines and differences go to fix units.

## Output (your folder)

- `results.tsv`: header `id<TAB>route<TAB>command<TAB>exit<TAB>first_error_line<TAB>form`; `exit` is a number, `needs-mount` or `not-runnable`.
- `trace-differences.tsv`: header `section<TAB>trace_says<TAB>seen`. `log.md` with the tool's version line.

**Before you finish:** every live route of the writer has a line; the scratch folder is empty. **Gates:** none.
**Summary counts:** lines run, refused, needs-mount, not-runnable, form ok and differs, trace differences, the checker's exit code when asked.
