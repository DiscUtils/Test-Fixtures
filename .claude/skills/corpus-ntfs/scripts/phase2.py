"""The NTFS plug-in of the Phase 2 engine (corpus-build section 6), the Linux side.

Images are made by mkntfs and written by ntfs-3g through fusemount.py in host steps, or imported from a Windows machine (a `closed`
design). The reference reader is Windows: the view is taken by the server job and read in by ../scripts/observe.py, never in the build VM.
The keys of the view are rules.md section 8's. Run by the engine, not by itself.
"""
import sys
from pathlib import Path

import envlib as el
import formats

RAW = Path(__file__).resolve().parents[1] / "machines" / "host" / "rawntfs.py"

_R = "reader"
REGISTRY = {"ntfs:" + k: (meaning, kind, enc, _R) for k, meaning, kind, enc in (
    ("index", "Entry: the index entry's size, allocated, four times, attributes and ea_size or reparse_tag; the root has none", "object", "object"),
    ("index_after", "Entry: the index entry after every file was opened, where it changed", "object", "object"),
    ("short_name", "Entry: the 8.3 name of this name", "text", "name"),
    ("links", "Entry: all long names of the object", "object", "list of paths"),
    ("path_raw", "Entry: the whole path as UTF-16 where a part of it is not valid UTF-16", "text", "hex"),
    ("attributes", "Entry: the record's file attribute flags", "object", "list of names"),
    ("allocated", "Entry: allocated length of the unnamed stream", "number", "bytes"),
    ("valid_length", "Entry: valid data length of the unnamed stream", "number", "bytes"),
    ("streams", "Entry: per named stream size, allocated, runs, content", "object", "object by stream name"),
    ("runs", "Entry: runs of the unnamed stream: first cluster of the file, cluster of the volume or -1, count", "object", "list of [vcn, lcn, count]"),
    ("security_descriptor", "Entry: the self-relative security descriptor", "text", "hex"),
    ("reparse", "Entry: reparse tag, data and print name", "object", "object"),
    ("object_id", "Entry: the object id", "text", "hex, 64 bytes"),
    ("usn", "Entry: the record's USN", "number", "integer"),
    ("compression", "Entry: compression of the object", "text", "none or lznt1"),
    ("case_sensitive", "Entry: a folder's case-sensitive flag", "text", "boolean"),
    ("content_through_reparse", "Entry: size and content of a WOF or deduplicated file as the filter gives it", "object", "object"),
    ("version", "Volume: NTFS version of FSCTL_GET_NTFS_VOLUME_DATA", "text", "major.minor"),
    ("dirty", "Volume: the dirty bit", "text", "boolean"),
    ("clusters", "Volume: total clusters", "number", "clusters"),
    ("free_clusters", "Volume: free clusters", "number", "clusters"),
    ("cluster_size", "Volume: bytes per cluster", "number", "bytes"),
    ("record_size", "Volume: bytes per file record", "number", "bytes"),
    ("mft_cluster", "Volume: first cluster of $MFT", "number", "cluster"),
    ("mft_mirror_cluster", "Volume: first cluster of $MFTMirr", "number", "cluster"),
    ("mft_valid_length", "Volume: valid length of $MFT", "number", "bytes"),
    ("volume_errors", "Volume: what the server refused when asked about the volume, by call", "object", "object"),
    ("file_system_name","Volume: the name the running driver says", "text", ""),
    ("longest_name", "Volume: the longest name the running driver says", "number", "UTF-16 units"),
    ("volume_features", "Volume: the flags the running driver says", "object", "list or object"),
    ("reserved_clusters", "Volume: clusters the running driver reserves", "number", "clusters"),
    ("physical_sector_size", "Volume: physical sector size the running driver says", "number", "bytes"),
    ("log_version", "Volume: $LogFile version of the newer restart page; none in a log that was never used", "text", "major.minor"),
)}


class Ntfs(formats.Format):
    REFERENCE_READER = "windows-server-2025"
    PACKAGES = ("ntfs-3g",)
    TAGS = {"ntfs-3g": "{}"}
    HOST_TOOLS = ("ntfslabel", "ntfscp", "truncate")   # poke.py is the engine's $POKE, fusemount.py the word $FUSE below
    MOUNT_TYPE = "ntfs3"
    DRIVER_CREATED = ("/",)
    REGISTRY = REGISTRY
    READERS = {"chkdsk": {"reader": "chkdsk", "origin": "system", "role": "checker", "version": "26100.32230"}}
    # ntfs3's lines about bad bytes; its notices (sector size, link count, a dirty volume) are left out
    KERNEL_PROBLEMS = r"ntfs3(\([^)]*\))?: .*(?i:error|corrupt|bad\b|invalid|fail|damaged|wrong|mismatch)"

    def host_argv(self, el, argv, step, img):
        """`$FUSE -o OPTIONS $IMG -- COMMAND...`: ntfs-3g mounts the image for one command (fusemount.py); COMMAND may start with $CONTENT."""
        if argv[0] != "$FUSE":
            return None
        if len(argv) < 6 or argv[1] != "-o" or argv[3] != str(img) or argv[4] != "--":
            raise el.Fatal(f"host step $FUSE: `$FUSE -o OPTIONS $IMG -- COMMAND...`: {' '.join(argv)[:160]}")
        cmd = argv[5:]
        if cmd[0] == "$CONTENT":
            cmd = ["python3", str(formats.word_script("$CONTENT", "ntfs")), *cmd[1:]]
        return ["python3", str(el.COMMON / "fusemount.py"), el.tool("ntfs-3g"), "-o", argv[2], str(img), "--", *cmd]

    def reader_result(self, case, run):
        """None: compare.py is no reader of its own, and the outside programs have their rows from ../scripts/readers_table.py."""
        return None

    def dump_commands(self, el, disks, numbers):
        # sys.executable: the engine looks a bare program name up among the pinned packages
        return [c for d in disks for c in (["ntfsinfo", "-m", "-f", d], [sys.executable, str(RAW), d])]

    def dump(self, el, img, others, numbers, cmdfile):
        text = super().dump(el, img, others, numbers, cmdfile)
        return text.replace(f"{sys.executable} {RAW}", "python3 rawntfs.py")   # no machine path in the dump

    def oracle(self, lines, facts, volume):
        out = []

        def differ(path, fact, view, dump):
            if view is not None and dump is not None and view != dump:
                out.append({"path": path, "fact": fact, "view": view, "dump": dump})
        vol = facts["volume"]
        for key, fact in (("label", "ntfs:vol.label"), ("ntfs:version", "ntfs:vol.version"), ("ntfs:cluster_size", "ntfs:boot.cluster_size"),
                          ("ntfs:record_size", "ntfs:boot.record_size"), ("ntfs:mft_cluster", "ntfs:boot.mft_cluster")):
            differ("/", fact, volume.get(key), vol.get(fact))
        by_number = {o["ntfs:inode.number"]: o for o in facts["objects"] if "ntfs:inode.number" in o}
        for x in lines:
            if x.get("object") is None:
                continue
            number, sequence = x["object"] & 0xFFFFFFFFFFFF, x["object"] >> 48
            o = by_number.get(number)
            if o is None:
                if "ntfs:vol.not_shown" not in vol:
                    differ(x["path"], "ntfs:inode.number", number, "no record in use")
                continue
            differ(x["path"], "ntfs:inode.sequence", sequence, o.get("ntfs:inode.sequence"))
            if x.get("type") == "file" and "ntfs:content_through_reparse" not in x and "ntfs:reparse" not in x:
                differ(x["path"], "ntfs:data.size", x.get("size"), o.get("ntfs:data.size"))
                names = [n for n in o.get("ntfs:inode.names", []) if not n.startswith("2:")]
                differ(x["path"], "ntfs:inode.names", x.get("nlink"), len(names) or None)
        return out


FORMAT = Ntfs()
