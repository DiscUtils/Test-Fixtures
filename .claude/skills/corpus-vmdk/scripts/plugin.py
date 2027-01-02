"""VMDK plug-in for the shared corpus tools in tools/corpus/common/ (conventions section 1, the plug-in contract): only what checklist.py needs."""

# build.writer values that make a case origin `writer`: VMware's programs are the reference writers; the others are `foreign`
CORE_WRITERS = ("vmware-vdiskmanager", "vmkfstools", "ovftool")
