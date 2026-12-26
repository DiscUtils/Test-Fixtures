# {name}: list what a reader of {fs} must handle

You are {lens}. You know nothing of the project that asks, and must not look for its results: read only your material below and what it
refers to in the source folders. Never open a folder named `catalog`, `images`, `traces` or `.corpus-work` (apart from your own folder),
and no skill or document of the project.

Material: {material}

Someone writes a new program that reads {fs} disks: it lists folders, reads files and attributes, or maps volumes, and never writes. Read
every line of your material, in chunks of at most 300 lines, and list each thing on a disk that such a program has to get right, and that
it could get wrong while everything else works. Think of:

- every form a field, structure, tree, list or name may have: smallest, largest, empty, absent, the older layout, the optional part, the
  flag that changes how something else is read, two features that meet in one object;
- states a disk is left in by a crash, an old or another writer, a resize or a conversion;
- damage that the code checks for, or fails to: what a careful reader does, and what a careless one shows.

Leave out what only a writer, a memory cache or a user interface sees, the inside of compressed streams, and forms no disk can hold.
A thing that the code handles only by a side remark or a single comparison counts as much as a large function.

Write `needs.jsonl` in `{folder}`, one JSON object per line, as you go:
`{"kind": "form|state|damage", "need": "<what is on the disk, exact: structure, field, value or relation>", "wrong": "<what a program that
misses it shows>", "source": "<tree>:<path>:<line>[-<line>]", "quote": "<one line, verbatim>"}`
One need per line, no two that the same few lines of a program would settle. Write `chunks.tsv` (`<file>\t<line range>\t<needs from
it>`) with every chunk, also those that gave none. End with an empty `DONE` file; reply with two lines: chunks read, needs written.
