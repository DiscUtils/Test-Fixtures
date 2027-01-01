# Corpus skills

Skills that build a disk format conformance corpus: disk images, each with an independent description of what it holds. Start with `corpus-pipeline`; it names the next one.

| Skill | For |
|---|---|
| `corpus-pipeline` | the eight steps, where a format stands, what to run next |
| `corpus-discover` | steps 1 to 5, sources to records, and the checks of step 8 |
| `corpus-build` | steps 6 and 7, images and their proof by outside readers (publishing: fixture.md section 1) |
| `corpus-consume` | testing a parser against the finished set |
| `corpus-unit` | the method of one worker unit, a file per kind; workers load it, the orchestrator does not |
| `corpus-base-setup`, `corpus-host-setup` | the build machine: base with ext4's tools, then the other formats' kernel and tools |
| `corpus-<fs>` | one format's plug-in, extractors, build engine part and pitfalls; on that format's branch |

Shared texts in `_shared/`: [case-rules](_shared/case-rules.md) (what a case is; above all others), [conventions](_shared/conventions.md) (working rules, layout, scope),
[record-format](_shared/record-format.md), [fixture](_shared/fixture.md), [environments](_shared/environments.md) (Linux VM, Windows VMs),
[rules-template](_shared/rules-template.md), [glossary](_shared/glossary.md); how to write a brief is in `corpus-unit`. The tools are listed in
[tools/corpus/README.md](../../tools/corpus/README.md).

## Branches

- `corpus-shared` holds the skills above, `tools/corpus/`, `schemas/`, `docs/` and DESIGN.md. `expect.py` and the setup skills know every format and stay here.
- `corpus-<fs>` adds only files of its format: `catalog/<fs>/`, `images/<fs>/` (no image data), `.claude/skills/corpus-<fs>/`, `tools/corpus/<fs>/`,
  `tools/corpus/common/tally_<fs>.py` with helpers and tests.
- A shared file is changed on `corpus-shared` and merged from there into every format branch. Format branches are never merged into each other or into `corpus-shared`.
- Some shared tests use ext4 and say `SKIPPED` where it is not checked out: a change to a shared script counts as tested only after a run on `corpus-ext4` too.

## A new machine

1. Check out the format's branch; install Python and `tools/corpus/requirements.txt`.
2. Run `corpus-base-setup`, then `corpus-host-setup` (not for ext4). They make `/opt/corpus` (tools, VM kernels, VM runtime, `env*.tsv`) and `/job` in WSL. Nothing is built before
   their `smoke.sh` passes.
3. `tools/corpus/common/fetch-sources.sh --fs <fs>` fills the source cache, `${CORPUS_SRC:-$HOME/.cache/corpus-src}/<name>/<tag>`, shared by all formats. Steps 1 to 5 need only
   this and the format's own tools.
4. Images are in no commit: fetch the release files, or build them again from their logs, into the image store (`images/<fs>/` of the main checkout, or `$CORPUS_IMAGE_STORE`), and
   check them with `verify-manifest.py`.
