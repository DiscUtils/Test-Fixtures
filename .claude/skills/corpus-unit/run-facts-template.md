# Run facts (template)

Written by the orchestrator to `.corpus-work/<fs>/run-facts.md` (git-ignored) in two parts, updated when a fact changes: at step 1,
before the fetch, the host and shells, the source cache and the sources and tags; at pre-flight the versions, writers, vocabulary,
gates and standing decisions. The driver hands out no worker before the file exists. Every unit reads it after its brief. It holds what is true of this run and this machine, so briefs do not repeat it. Short
lines, no history.

## Fields

- **Format:** name and what the catalog covers and excludes.
- **Versions** (pre-flight): rules file `catalog/<fs>/rules.md` version; record format version (`.claude/skills/_shared/record-format.md`).
- **Sources** (step 1): each name, tag and the paths that matter (or "see `catalog/<fs>/sources.json`").
- **Git in the source cache:** `export GIT_NO_LAZY_FETCH=1` before any `git` command there, so that no missing file contents are
  fetched from upstream. Keep this line.
- **Writers** (pre-flight): each writer in `sources.json` with its role (record-format section 9: `reference-writer`, `common-writer`,
  `reference-reader`, `foreign-creator`), spelled as there.
- **Host and shells** (step 1): which tool works (for example "Bash tool broken: use PowerShell"), the command for Git Bash, for WSL
  (Linux tools), the Python with its flags and path, where the source cache is.
- **Tools** (pre-flight): the format's pinned tools for `run` units: where each build is, how to call it, and the scratch folder.
- **Vocabulary** (pre-flight): terms of this format a unit would misread (names of reference kinds, track names, abbreviations).
- **Gates:** the step gates' command lines, if a unit runs them (otherwise the brief names them).
- **Standing decisions:** rulings that bind every unit (each one line, dated, who decided).

## Example (fictional format `examplefs`, Windows host with WSL)

```
# Run facts: examplefs
Format: examplefs 1 and 2 as one catalog; not the network variant.
Versions: rules.md version 1; record-format version 5.
Sources: see catalog/examplefs/sources.json (linux, exampletools, the examplefs specification).
Writers: mkexamplefs (reference-writer), exwriter (common-writer, forms stay byte edits in Phase 1).
Shells: the Bash tool does not work: use PowerShell.
  Git Bash: & "C:\Program Files\Git\bin\bash.exe" -c "..."
  WSL: $s | wsl -d Ubuntu -u root -- bash -c "tr -d '\r' | bash"   ($s a PowerShell here-string)
  Python with libclang: ~\.venvs\corpus\Scripts\python.exe -I (run scripts with -I)
Source cache: C:\Users\<user>\.cache\corpus-src
Git there: export GIT_NO_LAZY_FETCH=1 first; never fetch or download.
Vocabulary: "other-os track" = forms only another OS's readers accept; "base" = a mkexamplefs default image.
Standing decisions: exwriter is a writer and reader, not an authority (<date>, user).
```
