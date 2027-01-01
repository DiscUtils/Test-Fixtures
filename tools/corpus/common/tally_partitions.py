"""Partition tables' part of the image tally (tally.py): what the tables of a disk hold, from the bytes of the disk, as facts.

It reads the raw disk with the catalog's own parser (.claude/skills/corpus-partitions/scripts/partread.py), with nothing from the build log, a partitioning
tool or the kernel. The parser holds the rules of the catalog too; the broken ones are the fact partitions:check.broken, so the tally rule of a case
about a broken rule is `partitions:check.broken~<case>`.

Facts are a dict of the disk and one dict per partition, `/<number>`. VOCABULARY lists every name; catalog/partitions/facts.md is generated from it. A disk
whose sector 0 has a 0xEE entry is read as GPT; the design of an image that is to be read as another table is named in AS_MBR. Not run by itself."""
import sys
from pathlib import Path

import fixturelib as fl

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / ".claude" / "skills" / "corpus-partitions" / "scripts"))
import partread  # noqa: E402

CATALOG = "partitions"
STRUCTS = ("disk", "mbr", "chain", "gpt", "apm", "check")
VOLUME_PREFIXES = tuple(f"partitions:{x}." for x in STRUCTS)
WRONG_CHECKSUMS = ()            # a wrong CRC is a broken rule: check.broken
CHECKSUM_CASES = ()
AS_MBR = ("partitions-val-gpt-029",)

VOCABULARY = [("partitions:" + n, scope, src, meaning) for scope, names in (
    ("volume", [
        ("disk.table", "computed", "mbr, gpt or apm: the table that is read"), ("disk.id", "read", "the MBR's disk signature or the GPT's disk GUID"), ("disk.sector", "computed", "bytes of a sector"),
        ("disk.sectors", "computed", "sectors of the disk"), ("disk.refused", "computed", "why a lenient reader lists nothing"), ("disk.partitions", "computed", "partitions listed"),
        ("mbr.signature", "computed", "bytes 510 and 511 of sector 0 are 55 AA"), ("mbr.ee", "read", "the slots with type 0xEE"), ("mbr.ee_size", "read", "SizeInLBA of the first"),
        ("mbr.ee_boot", "read", "its boot flag is set"), ("mbr.real", "read", "the slots in use with another type"), ("mbr.slots", "read", "the slots in use"), ("mbr.types", "read", "their types"),
        ("mbr.unsigned", "computed", "entries with a type in a sector without the signature"), ("mbr.gap", "computed", "an empty slot lies ahead of one in use"), ("mbr.boot_other", "read", "a boot byte that is neither 00 nor 80"), ("mbr.extended", "computed", "extended partitions"),
        ("mbr.ext_type", "read", "the type of the first"), ("mbr.ext_slot", "read", "its slot"), ("mbr.ext_before_primary", "computed", "it lies in a slot ahead of a primary partition"),
        ("mbr.primaries", "computed", "slots in use that are no extended partition"), ("mbr.chs_other", "computed", "a CHS address that is not that of the LBA"),
        ("mbr.old_gpt", "computed", "a GPT header at LBA 1 and no 0xEE entry: the GPT is left from before"), ("mbr.zero_type", "read", "the slots with type 0x00 and a size"), ("mbr.nested", "computed", "an entry with a type that starts at LBA 0 and holds another one (an isohybrid image)"),
        ("mbr.boot_sector", "computed", "no table: sector 0 starts with a jump and a BIOS parameter block, and no used slot lies on the disk (uefi-spec 5.2.1)"),
        ("chain.ebrs", "computed", "extended boot records read"), ("chain.logicals", "computed", "logical partitions"), ("chain.backward", "computed", "a link to a lower sector"),
        ("chain.link_types", "read", "the types of the links"), ("chain.empty_record", "computed", "a record with a link and no partition"), ("chain.no_logical", "computed", "the only record is empty"),
        ("chain.link_small", "computed", "a link whose size does not cover the partition behind it"), ("chain.link_large", "computed", "a link that ends behind the extended partition"),
        ("chain.link_first", "computed", "a record has its link in an entry ahead of its partition"), ("chain.entry_3", "computed", "a record uses entry 3 or 4"),
        ("chain.two_links", "computed", "a record has two links"), ("chain.unsigned", "computed", "a sector where a record should stand has no signature"),
        ("gpt.copy", "computed", "primary or backup: the header that a right reader takes"), ("gpt.header_size", "read", "HeaderSize"), ("gpt.reserved_set", "computed", "a byte behind the 92nd of the header is not 0"),
        ("gpt.array", "read", "PartitionEntryLBA"), ("gpt.entries", "read", "NumberOfPartitionEntries"), ("gpt.entry_size", "read", "SizeOfPartitionEntry"),
        ("gpt.alternate_at_end", "computed", "the backup header is the last sector"), ("gpt.old_header_at_end", "computed", "the last sector holds a header's signature"), ("gpt.first_usable", "read", "FirstUsableLBA"), ("gpt.last_usable", "read", "LastUsableLBA"),
        ("gpt.copies_differ", "computed", "both copies are valid and their entries differ"), ("gpt.partial_sector", "computed", "the array ends within a sector"), ("gpt.behind", "computed", "bytes behind the array, up to 16 KiB, are not 0"),
        ("gpt.other_at_2", "computed", "sector 2 holds an entry and is not the array's"), ("gpt.used", "computed", "the entries in use"), ("gpt.gap", "computed", "an unused entry lies ahead of one in use"),
        ("gpt.residue", "computed", "unused entries with bytes that are not 0"),
        ("apm.block", "read", "sbBlkSize"), ("apm.blocks", "read", "sbBlkCount"), ("apm.packed", "computed", "entries every 512 bytes with larger blocks"), ("apm.count", "read", "pmMapBlkCnt of entry 1"),
        ("apm.map_size", "read", "the block count of the map's own entry"), ("apm.behind", "computed", "entries with a signature behind the count"), ("apm.unused", "computed", "entries of length 0"),
        ("check.broken", "computed", "the cases whose broken rule the disk shows"), ("check.where", "computed", "what is wrong on the disk, with its case where the catalog has one"),
    ]),
    ("object", [
        ("part.start", "computed", "its first byte"), ("part.first", "computed", "its first sector"), ("part.bytes", "computed", "its length in bytes"), ("part.sectors", "computed", "its length in sectors"),
        ("part.type", "read", "its type"), ("part.id", "read", "its unique GUID"), ("part.name", "read", "its name"), ("part.flags", "read", "boot byte, attributes or status word"),
        ("part.logical", "computed", "a logical partition"), ("part.relative", "read", "the start of a logical one as its record holds it"), ("part.slot", "read", "the entry of the record that holds it"),
        ("part.name_full", "computed", "the name fills its field"), ("part.name_rest", "computed", "characters behind the end of the name"), ("part.name_lone", "computed", "the name has half a surrogate pair"),
        ("part.type_full", "computed", "the type fills its field"), ("part.name_spaces", "computed", "the name ends in a space"), ("part.number", "computed", "its number"), ("part.data_start", "read", "pmLgDataStart"), ("part.data_count", "read", "pmDataCnt"),
    ])) for n, src, meaning in names]


def put(to, name, x):
    """A fact, left out when it does not hold; a number stays, a 0 too."""
    if not (x is None or x is False or isinstance(x, (str, list, dict)) and not x):
        to["partitions:" + name] = x


def boot_sector(disk, t):
    """Sector 0 is a volume's boot sector, not an MBR: a jump (EB xx 90 or E9), bytes per sector of the BPB a power of two from 512 to
    4096, and every slot with a type and a size ends past the disk (uefi-spec:uefi-2.11.txt:12376-12385: such an MBR is not valid)."""
    with open(disk, "rb") as fh:
        sec = fh.read(512)
    if not (sec[0] == 0xE9 or sec[0] == 0xEB and sec[2] == 0x90) or int.from_bytes(sec[11:13], "little") not in (512, 1024, 2048, 4096):
        return False
    total = Path(disk).stat().st_size // fl.SECTOR
    used = [(int.from_bytes(sec[454 + 16 * i:458 + 16 * i], "little"), int.from_bytes(sec[458 + 16 * i:462 + 16 * i], "little")) for i in range(4)
            if sec[446 + 16 * i + 4] and int.from_bytes(sec[458 + 16 * i:462 + 16 * i], "little")]
    return bool(used) and all(s + n > total for s, n in used)


def facts(disk):
    slug = Path(disk).name.split("-img")[0]
    t = partread.read(str(disk), fl.SECTOR, (), "mbr" if slug.startswith(AS_MBR) else None)
    vol, objects = {}, []
    put(vol, "disk.table", t.kind)
    put(vol, "disk.id", t.id)
    put(vol, "disk.refused", t.refused)
    put(vol, "disk.partitions", len(t.parts))
    for n, x in t.facts.items():
        put(vol, n, x)
    errors = list(t.errors)
    if t.kind == "mbr" and boot_sector(disk, t):     # a volume's boot sector: its boot code reads as slots that lie off the disk (PARTITIONS-CHK-MBR-037)
        sectors = vol.get("partitions:disk.sectors")
        vol = {"partitions:mbr.signature": True, "partitions:mbr.boot_sector": True, "partitions:disk.partitions": 0, "partitions:disk.sector": fl.SECTOR}
        put(vol, "disk.sectors", sectors)
        return {"volume": vol, "objects": [], "errors": []}
    if t.kind == "mbr":     # read here: partread.py lets an entry at LBA 0 hold others (PARTITIONS-VAL-MBR-020) and skips type 0x00
        with open(disk, "rb") as fh:
            sec = fh.read(512)
        ents = [(sec[446 + 16 * i + 4], int.from_bytes(sec[454 + 16 * i:458 + 16 * i], "little"), int.from_bytes(sec[458 + 16 * i:462 + 16 * i], "little")) for i in range(4)]
        put(vol, "mbr.zero_type", [str(i) for i, (typ, _, n) in enumerate(ents, 1) if typ == 0 and n])
        real = [(s, s + n, i) for i, (typ, s, n) in enumerate(ents, 1) if typ not in (0, 0xEE) and typ not in partread.EXT and n]
        nested = [(i, j) for a, b, i in real for c, d, j in real if i != j and a == 0 and a <= c and d <= b]
        put(vol, "mbr.nested", bool(nested))      # as xorriso writes it on purpose: valid (PARTITIONS-VAL-MBR-039), no broken rule
    if t.kind == "mbr":
        for name, text in (("link_first", "has the link before the partition"), ("entry_3", "uses entry 3 or 4"), ("two_links", "has two links"), ("unsigned", "has no signature")):
            put(vol, f"chain.{name}", any(said.startswith("the boot record") and said.endswith(text) for _, said in errors))
    put(vol, "check.broken", list(dict.fromkeys(r for r, _ in errors if r)))
    put(vol, "check.where", [f"{r}: {text}" if r else text for r, text in errors][:60])
    for n, p in sorted(t.parts.items()):
        o = {"path": f"/{n}"}
        put(o, "part.number", n)
        put(o, "part.name_spaces", (p["name"] or "").endswith(" "))
        put(o, "part.start", p["start"] * fl.SECTOR)
        put(o, "part.first", p["start"])
        put(o, "part.bytes", p["size"] and p["size"] * fl.SECTOR)
        put(o, "part.sectors", p["size"])
        put(o, "part.logical", "ebr" in p)
        for k in ("type", "id", "flags", "relative", "slot", "name_full", "name_rest", "name_lone", "type_full", "data_start", "data_count"):
            put(o, "part." + k, p.get(k))
        put(o, "part.name", p["name"] and p["name"].encode("utf-8", "replace").decode("utf-8"))
        objects.append(o)
    return {"volume": vol, "objects": objects, "errors": []}


def own_paths(cid, objects):
    """A case is a state of the table, so every partition is its own."""
    return {o["path"] for o in objects}


def facts_md():
    """catalog/partitions/facts.md, generated from VOCABULARY (tally.py facts-md)."""
    rows = ["# Partition table facts", "",
            "Generated by `tools/corpus/common/tally.py facts-md --fs partitions` from `VOCABULARY` in `tools/corpus/common/tally_partitions.py`; do not edit by hand.", "",
            "Every fact of a tally (fixture.md section 8) is `partitions:<structure>.<field>`. The tally rules (`tally-rules.tsv`) are expressions over these facts. Scope `volume`: a fact "
            "of the disk; `object`: a fact of one partition. Source `read`: a field of the disk; `computed`: derived from fields. A fact that does not hold is left out.", "",
            "| Fact | Scope | Source | Meaning |", "|---|---|---|---|"]
    return "\n".join(rows + [f"| `{n}` | {scope} | {src} | {meaning.replace('|', '/')} |" for n, scope, src, meaning in VOCABULARY]) + "\n"
