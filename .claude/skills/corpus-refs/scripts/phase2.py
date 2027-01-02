"""The ReFS plug-in of the Phase 2 engine (corpus-build section 6), the Linux side.

Images are imported from Windows Server (a `closed` design) or broken from a stored one in host steps by edit.py. The reference reader is Windows: the view
is taken by ../machine/refs.ps1 and read in by observe.py, never in the build VM. The keys of the view are rules.md section 8's. Run by the engine, not by itself.
"""
import sys
from pathlib import Path

import formats

HERE = Path(__file__).resolve().parent
RAW, EDIT = HERE / "rawrefs.py", HERE / "edit.py"

_R = "reader"
REGISTRY = {"refs:" + k: (meaning, kind, enc, _R) for k, meaning, kind, enc in (
    ("index", "Entry: what the folder's own row says: size, allocated, four times, attributes and ea_size or reparse_tag; the root has none", "object", "object"),
    ("short_name", "Entry: the 8.3 name of this name", "text", "name"),
    ("links", "Entry: all names of the object", "object", "list of paths"),
    ("path_raw", "Entry: the whole path as UTF-16 where a part of it is not valid UTF-16", "text", "hex"),
    ("attributes", "Entry: the file attribute flags", "object", "list of names"),
    ("allocated", "Entry: allocated length of the unnamed stream", "number", "bytes"),
    ("valid_length", "Entry: valid data length of the unnamed stream", "number", "bytes"),
    ("streams", "Entry: per named stream size, allocated, runs, content", "object", "object by stream name"),
    ("snapshots", "Entry: per snapshot size, allocated, runs, content", "object", "object by snapshot name"),
    ("runs", "Entry: runs of the unnamed stream: first cluster of the file, cluster of the volume or -1, count", "object", "list of [vcn, lcn, count]"),
    ("security_descriptor", "Entry: the self-relative security descriptor", "text", "hex"),
    ("reparse", "Entry: reparse tag, data and print name", "object", "object"),
    ("need_ea", "Entry: names of the extended attributes marked as needed", "object", "list of names"),
    ("file_id", "Entry: the 128-bit file id, FOLDER:NUMBER", "text", "hex:hex"),
    ("integrity", "Entry: kind of the checksums of the file's data", "text", "none, crc32c, crc64 or sha256"),
    ("case_sensitive", "Entry: a folder's case-sensitive flag", "text", "boolean"),
    ("version", "Volume: version by FSCTL_GET_REFS_VOLUME_DATA", "text", "major.minor"),
    ("dirty", "Volume: the dirty bit", "text", "boolean"),
    ("clusters", "Volume: total clusters", "number", "clusters"),
    ("free_clusters", "Volume: free clusters", "number", "clusters"),
    ("reserved_clusters", "Volume: clusters the running driver reserves", "number", "clusters"),
    ("promised_clusters", "Volume: clusters that files reserved, that read as zeros and that lie nowhere yet; Windows counts them as used", "number", "clusters"),
    ("cluster_size", "Volume: bytes per cluster", "number", "bytes"),
    ("resident_limit", "Volume: the longest content the running driver keeps in a record", "number", "bytes"),
    ("metadata_checksum", "Volume: kind of the checksums of pages", "text", "none, crc32c, crc64 or sha256"),
    ("volume_errors", "Volume: what the server refused when asked about the volume, by call", "object", "object"),
    ("file_system_name", "Volume: the name the running driver says", "text", ""),
    ("longest_name", "Volume: the longest name the running driver says", "number", "UTF-16 units"),
    ("volume_features", "Volume: the flags the running driver says", "object", "list or object"),
    ("physical_sector_size", "Volume: physical sector size the running driver says", "number", "bytes"),
)}


class Refs(formats.Format):
    REFERENCE_READER = "windows-server-2025"
    PACKAGES = ()
    DUMP_TOOL = ("rawrefs", "1")    # the dump is our own raw reader
    READERS_TABLE = "corpus-refs/scripts/confirm.py"
    HOST_TOOLS = ()
    MOUNT_TYPE = "refs"
    DRIVER_CREATED = ("/", "/System Volume Information")
    REGISTRY = REGISTRY
    KERNEL_PROBLEMS = r"refs(\([^)]*\))?: .*(?i:error|corrupt|bad\b|invalid)"    # no kernel here reads ReFS: the observation has no lines

    def host_argv(self, el, argv, step, img):
        """`$EDIT $IMG WHAT [ARGUMENT...]`: edit.py"""
        if argv[0] != "$EDIT":
            return None
        if len(argv) < 3 or argv[1] != str(img):
            raise el.Fatal(f"host step $EDIT: `$EDIT $IMG WHAT [ARGUMENT...]`: {' '.join(argv)[:160]}")
        return [sys.executable, str(EDIT), *argv[1:]]

    def reader_result(self, case, run):
        """None: the outside programs have their rows from confirm.py."""
        return None

    def dump_commands(self, el, disks, numbers):
        return [[sys.executable, str(RAW), "show", d] for d in disks]

    def dump(self, el, img, others, numbers, cmdfile):
        return super().dump(el, img, others, numbers, cmdfile).replace(f"{sys.executable} {RAW}", "python3 rawrefs.py")   # no machine path in the dump

    def oracle(self, lines, facts, volume):
        out, vol = [], facts["volume"]

        def differ(path, fact, view, dump):
            if view is not None and dump is not None and view != dump:
                out.append({"path": path, "fact": fact, "view": view, "dump": dump})
        for key, fact in (("refs:version", "refs:boot.version"), ("refs:cluster_size", "refs:boot.cluster_size"), ("sector_size", "refs:boot.sector_size"), ("refs:metadata_checksum", "refs:page.digest")):
            differ("/", fact, volume.get(key), vol.get(fact))
        if vol.get("refs:log.waiting") or vol.get("refs:vol.stopped"):   # the view is of the volume after replay
            return out
        known = {o["path"]: o for o in facts["objects"]}
        for x in lines:
            o = known.get(x["path"].encode("utf-16-le", "surrogatepass").decode("utf-16-le", "replace"))      # the tally gives half a pair as U+FFFD
            if o is None:
                if facts["objects"] and not x["path"].startswith("/System Volume Information"):
                    differ(x["path"], "refs:name.row", x.get("type"), "no such name")
                continue
            if x.get("type") == "file" and x["path"].isprintable():       # two names with half a pair look the same in the tally
                differ(x["path"], "refs:data.size", x.get("size"), o.get("refs:data.size"))
                differ(x["path"], "refs:file.links", x.get("nlink"), o.get("refs:file.links"))
        return out


FORMAT = Refs()
