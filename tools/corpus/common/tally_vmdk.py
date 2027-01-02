"""The tally part of the vmdk set. It has no facts: a container has no dump tool that states its structures, and what an image holds is in the exact edits of the
case's record and in the answers of readers.tsv. The rule of every case is therefore `-`."""
VOLUME_PREFIXES = ("vmdk:",)
VOCABULARY = []


def facts(disk):
    return {"volume": {}, "objects": [], "errors": []}


def facts_md():
    return "# Facts of the `vmdk` tally\n\nNone: what an image holds is in the exact edits of its case's record (`cases.jsonl`) and in `readers.tsv`.\n"
