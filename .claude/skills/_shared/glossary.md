# Corpus glossary
Words that no other text defines. A case, its class and its name: [case-rules.md](case-rules.md). A record's fields and words, writers' roles, candidates and gaps:
[record-format.md](record-format.md). The files of an image, tally, manifest, view, dump and placeholders: [fixture.md](fixture.md). Orchestrator, worker, reviews:
[conventions.md](conventions.md) 0.

| Term | Meaning |
|---|---|
| Catalog | `catalog/<fs>/`: a format's records, candidates, sources, rules and tables |
| Case rule, tally rule | The rule book `case-rules.md` says what a case is; a tally rule (`tally-rules.tsv`) is an expression over facts that says whether an image holds a given case |
| Form | The bytes and structures as they sit on disk. "Scenario" is the one-line text of a case's form. Never an operation |
| State | A condition of a whole image: clean, dirty log, orphans present, half migrated. An image holds one |
| Past form | A form that no writer makes at its latest release; still a case, built by an older writer or an edit |
| Leniency | A form that the format's original program accepts beyond the text of its specification |
| Anchor | One item of an extracted list (a field, flag, value, checker problem), named by its `key` |
| Trace | `traces/<tool>.md`: what a tool's code does for each option, with source lines |
| Original driver | The authoritative implementation of a format: the Linux kernel for a Linux filesystem, Windows for a Windows format |
| Reader, checker | A program that lists or reads files; a program that judges structures (e2fsck) |
| Outside reader | A reader that is neither ours nor the program under test; the only kind that proves an image |
| Proven | Of an image: outside readers gave the expected data, by `readers.tsv` (rule book, D). The manifest's field `proven` says less: that a wrong reader of ours gives another answer than a right one, so that the image tells them apart |
| Unobserved | What neither a source nor a run has settled |
| Program under test | The parser that consumers test (DiscUtils). Never a source of truth, never a reason for a case |
| Oracle | An outside program that reports what an image holds: the original driver for the view, its debug tool for the dump |
| Fixture | One image, or one set of images that belong together, with its text files in `images/<fs>/`; named by its slug |
| Slug | A fixture's name: the case name in lower case for a broken image, `<fs>-val-<topic>` for a shared valid one |
| Base fixture | The one valid fixture made with the format tool's defaults; home of every valid case that they can hold |
| Topic fixture | A valid fixture that differs from the defaults only by what one option or state needs |
| Gap fixture | A valid fixture for cases that the coverage report shows in no image |
| Home | The fixture whose build aims at a case |
| Clash | Two cases that cannot share an image: settings or files conflict, or one hides what the other shows |
| Subject, control | The object that has the case; the nearest ordinary object without it |
| Field edit | Writing exact bytes at exact places into a base image; `poke.py` and debugging tools do it |
| Base (of an edit) | The sound image that an edit starts from |
| Cut point | The moment between two writes at which a writer is stopped to leave an unfinished state |
| Build log | `<slug>.build.json`: every command that made the image. The one file of a fixture that cannot be made again |
| Regenerate | Make a fixture's derived files again from its image and build log |
| Image store | Where the images live, outside git: `images/<fs>/` of the main checkout or `$CORPUS_IMAGE_STORE` |
| Metadata-only image | An image of a huge volume with the file contents left out (`e2image`, `xfs_metadump`) |
| Deviation | A recorded, known difference between the program under test and the expected data |
| Wave | The units of a run's step that are merged, committed and sampled together |
