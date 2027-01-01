# Kind: fetch (step 1)

Four parts; the brief names one. No packet. Gates: none, except lint in `keys-locators`.

## Part source: one source is in the cache at its pinned version
**Brief supplies:** the source, the downloads allowed (name, URL, version; nothing else may be downloaded), whether this unit also does includes and the plug-in.

1. **Pin** in `sources.json`: a release tag from `git ls-remote --tags`, never a branch, or a tarball URL and version; and `paths`: what reads or writes structures on disk, plus
   the manual or changelog, no build glue. `name` is the cache folder, unique, normally the last part of the repository URL. Edit only your source's entry, under the lock that the
   fetcher takes too: `mkdir catalog/<fs>/sources.json.lock` (wait while it exists), edit, `rmdir`.
2. **Git source:** `tools/corpus/common/fetch-sources.sh --fs <fs> --source <name>` until it exits 0. Other catalogs share the checkout; the script only adds paths, and writes
   `commit` and `history_from` back.
3. **Archive or document:** download into `<cache>/.downloads/`, unpack or copy to `<cache>/<name>/<version>/`. Convert a document to text with section numbers and tables kept,
   with a converter that is there (antiword, catdoc, pandoc, a small reader of your own); if none works, keep the original and say so.
4. **Includes:** `follow-includes.py --fs <fs>` lists headers outside `paths`. Add those with on-disk structures, constants, or helpers that decide values on disk (byte order,
   time); list every other one in `includes-left-out.tsv` (`path reason`). Fetch again.
5. **Plug-in** (formats with git trees): `scripts/plugin.py` after conventions section 1, with the ext4 plug-in as the model. Check the release-tag patterns against the tags that
   `git tag` really lists. It must load: `python -c "import sys; sys.path.insert(0,'tools/corpus/common'); import gitrel; gitrel.load_plugin('<fs>')"`.

**Check:** every path is there at the tag; no `<...>` left in the entry; `follow-includes.py` lists nothing that is neither added nor left out with a reason. **Counts:** paths,
headers added and left out.

## Part facts: answers for `rules.md`
Write `answers.md`: a `##` section per question, a few lines each, every claim with a pointer, "not stated" where the sources are silent.

1. **Checker:** none, or its repair command that asks nothing and repairs all it can; its exit codes; whether they tell clean, repaired, left and stopped apart; the code on a sound
   volume (a `run` unit confirms it); what stops it.
2. **Log or state flags:** who sets and clears them; what the reference reader and the checker do on an unclean volume; what a replay counts as.
3. **Reader:** the path from open or mount to file data, and the options that change how existing forms are read.
4. **Outside readers:** working systems and tools of other origin that read this format, where each runs, and which could be the two of a broken image.
5. **Places:** structures that an allocator places and an edit must reach, with the formula that finds each from fixed fields; a closed list of reference kinds.
6. **Edit values:** byte order, packing, and every derived value that an edit can make stale (checksums, counts, copies).
7. **Compressed structures:** which, and whether a writer can store each uncompressed.
8. **Objects:** what a reader resolves, and which structs belong to each.
9. **Authority:** what defines the format, and where the reference reader departs from it. Stop searching after 20 minutes.
10. **The rest:** the one pinned build host; which options are settings and which are actions; the oldest release tag in each history (the cut-off).

## Part keys-locators: `keys.tsv` and `locators.tsv`
Write `scripts/make-keys.py` and `scripts/make-locators.py` (arguments `--lists`, `--out`; the ext4 scripts are the model) and run them into your folder.
- `keys.tsv` (`key tool kind pointer`): `<tool>:<option>` for every option in `lists/recipe/`, `<tool>:env`, `mount:<option>`, `<file>:<key>`. Actions and arguments are no keys.
- `locators.tsv` (`structure size locator kind pointer`; kind `fixed` or `field`): every struct of the on-disk list, every structure that `rules.md` names, and each variable part
  behind a fixed one as its own row with an empty `size`, offsets counted from its start. Leave none out: an edit to a structure without a row fails lint.

**Check:** both scripts run from a fresh shell; `lint-catalog.py` takes both files; name each struct without a row and why.

## Part other-writers: what the reference writer does not make
From the specification, the peers' sources and the reference reader's open path, find forms that closed systems, peer drivers or old versions write and the reference writer does
not. Write `findings.tsv` (`area form writers reference_behaviour kind pointer notes`; kind `candidate` or `scope?`), one row per form, and `summary.md` under 40 lines with the
scope questions explained. Every area of the brief has rows or the line "nothing material". About 25 turns.
