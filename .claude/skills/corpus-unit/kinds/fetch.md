# Kind: fetch

Implements corpus-discover step 1, "Fetch" (and "The plug-in"). One script unit per source (the last one, or its own, does the includes and the plug-in): the source is in
the cache at its pinned version, its paths exist, and the headers the sources include are listed. Common rules: corpus-unit.

**Brief supplies:** the source, whether the unit also does items 5 and 6, the downloads to make (names, URLs, versions; within the standing approval of conventions, "Sources", or approved by the user: nothing else may be downloaded), the sources to pin that are
not pinned yet, and the plug-in decision (a spec-only format needs none).

**Packet:** none. Inputs: `catalog/<fs>/sources.json`, the cache (`${CORPUS_SRC:-$HOME/.cache/corpus-src}`).

## Method

1. **Pin open versions.** For each source the brief names, pin the exact version in `sources.json` (a release tag from
   `git ls-remote --tags`, never a branch; a tarball URL and version) and its `paths`: what reads or writes on-disk structures, plus
   the manual or changelog; not build glue. A source's `name` is its folder in the cache: unique, and for a git source normally
   the last part of its repository URL. Remove a path that does not exist at the tag and say so in `log.md`. You may edit your own source's entry of `sources.json` for this and for
   nothing else, under the lock the fetcher also takes, since other units write the file too: `mkdir catalog/<fs>/sources.json.lock` (wait while it exists), edit, `rmdir` it.
2. **Git sources:** `tools/corpus/common/fetch-sources.sh --fs <fs> --source <name>` (it retries a slow server a few times). It is shared with other catalogs: it only adds paths to a
   shared checkout and locks it. It writes `commit` and `history_from` back. Fix and rerun until it exits 0.
3. **Archive sources** (a release tarball): download into `<cache>/.downloads/`, unpack as plain files to `<cache>/<name>/<version>/`,
   set `paths` to the files that matter.
4. **Document sources** (a specification): download into `<cache>/<name>/<version>/`; convert to text, keeping section numbers and
   tables, with a converter already on the machine (antiword, catdoc, pandoc, a standard-library reader you write in `tmp/`). If none
   works keep the original and say so. Do not install packages.
5. **Includes:** `python tools/corpus/common/follow-includes.py --fs <fs>` lists headers the driver includes that are not in
   `paths`. Add each that defines on-disk structures or constants, or helpers that decide on-disk values (byte order, time
   conversion); leave kernel plumbing out; rerun the fetcher. Write every header left out, with a reason, to
   `.corpus-work/<fs>/fetch/sources/includes-left-out.tsv` (`path<TAB>reason`).
6. **Plug-in** (format with git trees): write `scripts/plugin.py` in your unit folder (the orchestrator installs it as
   `.claude/skills/corpus-<fs>/scripts/plugin.py`), following conventions section 1 ("The plug-in contract") and the ext4 plug-in as
   the example: `TREES` (primary tree prefix `""`; release-tag regexes checked against the tags `git tag` really lists, with what they
   include and exclude noted in `log.md`; `cutoff` = the oldest release tag of the history), `INCLUDE_ROOTS`, `BLOCK_IO`
   (the real block-read call names), `WRITER_COMMAND`, `SAMPLE_FILE`, `derived_names`, `CORE_WRITERS`, `VOLUME_KINDS`. Check it
   loads: `python -c "import sys; sys.path.insert(0,'tools/corpus/common'); import gitrel; p=gitrel.load_plugin('<fs>'); print(sorted(n for n in dir(p) if n.isupper()))"`.

## Output

Changes to `sources.json`, the cache, `includes-left-out.tsv`, `scripts/plugin.py` (when the format has one), `log.md`.

## Before you finish

A git source: `fetch-sources.sh --fs <fs> --source <name>` exits 0; an archive or document: every file of `paths` is in the cache. No `<...>` placeholder left in the source's entry; `follow-includes.py` lists nothing that is neither
added nor in `includes-left-out.tsv`; the plug-in loads.

**Gates:** none. **Summary counts:** sources fetched, paths per source, headers added, headers left out, `unobserved`/missing documents.
