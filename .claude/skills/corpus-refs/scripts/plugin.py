"""ReFS plug-in for the shared corpus tools in tools/corpus/common/ (conventions section 1, the plug-in contract)."""

# build.writer values that make a case origin `writer`
CORE_WRITERS = ("windows",)

# applies_to kinds that make a rule volume-scoped
VOLUME_KINDS = ("volume", "superblock", "checkpoint", "container", "log", "version 1 volume")
