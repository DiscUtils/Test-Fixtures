"""Partition tables' part of the Phase 2 engine (tools/corpus/phase2/formats.py says what each name is for): the writers as host steps, the listing that
the design says the disk holds, and the view of a disk through the kernel's own partition devices. Nothing is mounted.

What the kernel does not say (type, flags, MBR and Apple names, the disk's ID) the view takes from libblkid, run in the VM. The host's part and the build
VM's; imported, not run. `linux:` sources are v7.3."""
import re
import sys
from pathlib import Path

import formats

HERE = Path(__file__).resolve().parent
OWN = {"$FEED": "feed.py", "$PARTEDIT": "partedit.py"}
COLUMNS = "NR,START,SECTORS,SIZE,TYPE,UUID,NAME,FLAGS,SCHEME"
HASH_LIMIT = 4 << 30            # a larger partition is not read whole: no content, and its samples are the reader table's (readers.py)
EXTENDED = ("0x5", "0xf", "0x85")
KINDS = {"dos": "mbr", "gpt": "gpt", "mac": "apm"}

REGISTRY = {
    "partitions:table": ("Disk: the kind of table that libblkid finds (PTTYPE): mbr, gpt or apm", "named", "mbr, gpt or apm", "reader"),
    "partitions:start": ("Partition: the first byte, from the kernel's /sys/block/<disk>/<partition>/start", "number", "bytes from the start of the disk", "reader"),
    "partitions:type": ("Partition: the type, from libblkid", "text", "MBR: 0x and the byte; GPT: the GUID in small letters; Apple: the text", "reader"),
    "partitions:id": ("Partition: the GPT's own GUID, from the kernel's PARTUUID; null for the other tables, which store none", "text", "GUID in small letters", "reader"),
    "partitions:name": ("Partition: the name, from libblkid; null in an MBR, which has none", "text", "text", "reader"),
    "partitions:kernel_name": ("Partition: the kernel's PARTNAME, only where it is not `partitions:name`: the kernel cuts a GPT name to 8 bits a character (block/partitions/efi.c)", "text", "text", "reader"),
    "partitions:flags": ("Partition: the MBR's boot byte or the GPT's attributes, from libblkid; null for an Apple map, whose status word it does not read", "text", "0x and hex digits", "reader"),
}


def unescaped(text):
    """The text behind libblkid's \\xNN escapes."""
    return re.sub(rb"\\x([0-9a-fA-F]{2})", lambda m: bytes([int(m[1], 16)]), text.encode("utf-8")).decode("utf-8", "replace")


def listed(text):
    """The rows of `partx -P`: [{column: value}]."""
    return [{k: unescaped(v) for k, v in re.findall(r'([A-Z]+)="((?:[^"\\]|\\.)*)"', x)} for x in text.splitlines() if x.startswith("NR=")]


class Partitions(formats.Format):
    PACKAGES = ("util-linux", "gptfdisk", "parted", "pdisk")
    NO_MOUNT = True
    DISK_WRITES = True
    CONTENT_STREAM = 2
    CASE_FOLDERS = False
    OBJECT_NUMBERS = False
    READER_OPTIONS = ()
    HOST_TOOLS = ("sfdisk", "sgdisk", "parted")
    # what the kernel says of a table that is not as it should be; `unable to read` is the refusal itself
    KERNEL_PROBLEMS = r"(?:GPT:|Alternate GPT is invalid|Primary GPT is invalid|partition table beyond EOD|start \d+ is beyond EOD|size \d+ extends beyond EOD|partition table partially beyond EOD|could not be added)"
    REGISTRY = REGISTRY

    def tool_env(self, prefixes):
        return {"TZ": "UTC", "LC_ALL": "C.UTF-8"}

    def writer_env(self, prefixes):
        return {"LC_ALL": "C.UTF-8"}

    # ---- steps
    def host_argv(self, el, argv, step, img):
        """`$FEED TEXT -- sfdisk|pdisk ARGS`: a writer with its commands on standard input; `$PARTEDIT $IMG EDIT ...`: the field editor."""
        script = OWN.get(argv[0])
        if script is None:
            return None
        rest = list(argv[1:])
        if argv[0] == "$FEED":
            if len(rest) < 4 or rest[1] != "--" or rest[2] not in ("sfdisk", "pdisk") or rest[-1] != str(img):
                raise el.Fatal(f"host step $FEED: `$FEED TEXT -- sfdisk|pdisk ... $IMG`: {' '.join(argv)[:120]}")
            rest[2] = el.tool(rest[2])
        elif len(rest) < 2 or rest[0] != str(img):
            raise el.Fatal(f"host step $PARTEDIT: `$PARTEDIT $IMG EDIT ...`: {' '.join(argv)[:120]}")
        return ["python3", str(HERE / script), *rest]

    def inside(self, commands, fx):
        """The design's listing; without the status words of an Apple map, which no reader of the view shows."""
        found = fx.get("listing")
        return {p: {k: v for k, v in x.items() if k != "partitions:flags"} for p, x in found.items()} if found and fx.get("table") == "apm" else found

    # ---- the kernel
    def open_commands(self, dev, mnt, mtype, options):
        return [[sys.executable, str(HERE / "openpart.py"), dev]]

    def close_commands(self, dev, mnt):
        return [[sys.executable, "-c", "pass"]]

    def view_options(self, mount):
        return []

    @staticmethod
    def kernel_parts(disk="vda"):
        """{number: {"node", "start", "size" (bytes), "name", "id"}} of the partition devices the kernel made."""
        out = {}
        for p in Path(f"/sys/block/{disk}").glob(f"{disk}*"):
            if not (p / "partition").is_file():
                continue
            said = dict(x.split("=", 1) for x in (p / "uevent").read_text(errors="replace").splitlines() if "=" in x)
            out[int((p / "partition").read_text())] = {"node": f"/dev/{p.name}", "start": int((p / "start").read_text()) * 512, "size": int((p / "size").read_text()) * 512,
                                                       "name": said.get("PARTNAME"), "id": said.get("PARTUUID")}
        return out

    @staticmethod
    def library(vm):
        """libblkid's table: ({"PTTYPE", "PTUUID"}, {number: row})."""
        from fixturelib import SECTOR   # noqa: F401  (512 on a plain device; the device tells its own)
        said = vm.run_tool([vm.tool("blkid"), "-p", "-o", "export", vm.DEV])["output"]
        rows = vm.run_tool([vm.tool("partx"), "--bytes", "-P", "-o", COLUMNS, vm.DEV])["output"]
        return dict(x.split("=", 1) for x in said if "=" in x), {int(r["NR"]): r for r in listed("\n".join(rows))}

    def view(self, vm, seed):
        table, rows = self.library(vm)
        kind, lines, parts = KINDS.get(table.get("PTTYPE")), [], self.kernel_parts()
        if any(len(k["id"] or "") == 36 for k in parts.values()) and kind != "gpt":
            kind, table, rows = "gpt", {}, {}       # the kernel reads the GPT where the library takes the MBR: a disk without a protective entry
        for n, k in sorted(parts.items()):
            row = rows.get(n, {})
            if row and int(row["START"]) * 512 != k["start"]:
                row = {}                # the library took another table or another entry: its words are not about this partition
            if kind == "mbr" and n < 5 and row.get("TYPE") in EXTENDED:
                continue            # the extended partition: a device of two sectors, and no partition of the list
            line = {"path": f"/{n}", "type": "file", "size": k["size"], "content": None, "category": "ordinary", "errors": None, "partitions:start": k["start"], "partitions:type": row.get("TYPE") or None,
                    "partitions:id": k["id"].lower() if kind == "gpt" and k["id"] else None, "partitions:name": row.get("NAME", "") if kind != "mbr" and row else None,
                    "partitions:flags": row.get("FLAGS") if kind != "apm" else None}
            if kind == "gpt" and (k["name"] or "") != (line["partitions:name"] or ""):
                line["partitions:kernel_name"] = k["name"]
            if k["size"] <= HASH_LIMIT:
                try:
                    line["content"] = vm.access(line["path"], "read", vm.content_of, k["node"], k["size"])
                    if line["path"] in (vm.CONTENTS.get("files") or {}):
                        line["content"].update(vm.ranges_of(line["path"], k["node"], k["size"]))
                except OSError as e:
                    line["errors"] = {"read": vm.errno_name(e)}
            lines.append(line)
        if any("partitions:kernel_name" in x for x in lines):        # a key is on every line of a view or on none
            for x in lines:
                x.setdefault("partitions:kernel_name", None)
        ident = table.get("PTUUID")
        return lines, {"label": None, "uuid": ident, "partitions:table": kind}

    def read_case(self, vm, case):
        """A case is a state of the table: every partition is read to its end, a large one at both ends."""
        for n, k in sorted(self.kernel_parts().items()):
            vm.step("access", f"/{n}", "read")
            with open(k["node"], "rb") as f:
                if k["size"] > HASH_LIMIT:
                    for at in (0, k["size"] - (1 << 20)):
                        f.seek(at)
                        f.read(1 << 20)
                    continue
                while f.read(1 << 20):
                    vm.tick()
        return "reads-as-valid"

    def case_lines(self, lines, case, folder):
        return lines

    # ---- dump and oracle
    def dump_commands(self, el, disks, numbers):
        from fixturelib import SECTOR
        size = ["--sector-size", str(SECTOR)] if SECTOR != 512 else []
        return [["blkid", "-p", disks[0]], ["partx", "--bytes", *size, "-o", COLUMNS, disks[0]], ["sfdisk", *size, "--dump", disks[0]]]

    def dump(self, el, img, others, numbers, cmdfile):
        """The base's, but a program that finds no table and says nothing (blkid) is an answer."""
        import subprocess
        parts = []
        for argv in self.dump_commands(el, [str(img) if img.parent == Path("/dev") else img.name], numbers):
            r = subprocess.run(el.resolved(argv), cwd=img.parent, env=el.tool_env(), capture_output=True, text=True, errors="replace")
            text = f"$ {' '.join(argv)}\n" + r.stderr + r.stdout
            parts.append(text + ("" if text.endswith("\n") else "\n") + (f"# exit {r.returncode}\n" if r.returncode else ""))
        return "".join(parts)

    def unread_blocks(self, line, facts):
        return []

    def oracle(self, lines, facts, volume):
        """The view against the catalog's own parser (tally_partitions.py)."""
        out, vol = [], facts["volume"]
        if volume.get("state") in ("refused", "hangs", "crashes"):
            return out

        def differ(path, fact, a, b):
            if a != b:
                out.append({"path": path, "fact": fact, "view": a, "dump": b})
        differ("/", "table", volume.get("partitions:table"), vol.get("partitions:disk.table"))
        differ("/", "id", volume.get("uuid"), vol.get("partitions:disk.id"))
        ours, theirs = {o["path"]: o for o in facts["objects"]}, {x["path"]: x for x in lines}
        for p in sorted({*ours, *theirs}):
            if p not in ours or p not in theirs:
                out.append({"path": p, "fact": "partition", "view": "present" if p in theirs else "not listed", "dump": "present" if p in ours else "not listed"})
                continue
            f, x = ours[p], theirs[p]
            for name, key in (("start", "partitions:start"), ("bytes", "size"), ("type", "partitions:type"), ("id", "partitions:id"), ("name", "partitions:name"), ("flags", "partitions:flags")):
                if name == "flags" and x[key] is None or name == "bytes" and f"partitions:part.{name}" not in f:
                    continue
                differ(p, name, x[key] if name != "name" else x[key] or None, f.get(f"partitions:part.{name}"))
        return out

    def check(self, el, img, others, volume):
        return None

    def plain_volumes(self):
        """What the writers make without an edit: each table, with its usual kinds of partitions."""
        feed = lambda text, tool: ["sh", "-c", f"printf '{text}' | {tool} $0 >/dev/null", "$IMG"]  # noqa: E731
        dos = "label: dos\\nstart=2048,size=8192,type=83\\nstart=10240,size=20480,type=5\\nstart=12288,size=4096,type=83\\nstart=18432,size=4096,type=7\\n"
        gpt = "label: gpt\\nstart=2048,size=8192,type=L\\nstart=10240,size=4096,type=L\\n"
        return [(feed(dos, "sfdisk -q"), 16 << 20), (feed(gpt, "sfdisk -q"), 16 << 20), (["sgdisk", "-n", "1:2048:+2M", "-n", "2:8192:+1M", "$IMG"], 16 << 20),
                (["parted", "-s", "$IMG", "mklabel", "mac", "mkpart", "a", "hfs+", "2048s", "8191s"], 16 << 20)]


FORMAT = Partitions()
