"""NTFS plug-in for the shared corpus tools in tools/corpus/common/ (conventions section 1, the plug-in contract).
NTFS has no git trees of its own to survey, so only the names that checklist.py needs are given."""

# build.writer values that make a case origin `writer`: Windows is the reference writer; the Linux tools are `foreign`
CORE_WRITERS = ("windows",)

# applies_to kinds that make a rule volume-scoped
VOLUME_KINDS = ("volume",)
