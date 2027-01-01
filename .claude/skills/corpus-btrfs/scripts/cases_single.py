"""Images of one device for options and structures that the defaults of mkfs.btrfs do not give: checksum types, node sizes, mixed groups, files set up by mkfs.btrfs itself, fs-verity.
Imported by make-designs.py."""
from cases_files import half
from cases_volumes import simple_files
from designlib import Image


def large_items():
    im = Image("btrfs-val-large-items", ["-L", "caf\udce9"], mount=["max_inline=4095"], purpose="items near the size limits: inline data of 4095 bytes, a link of 4095 bytes, attributes over several leaves and one that fills a leaf")
    with im.case("BTRFS-VAL-EXTENT-002", "Takes 2048 for the limit of inline data and cuts or refuses the file. Right: 4095 bytes out of the leaf."):
        im.w("/m", 4095)
        im.sync()
    im.case("BTRFS-VAL-SUPER-008", "Decodes the label as UTF-8 and refuses the volume, or changes the byte. Right: the bytes 63 61 66 E9.", root=True)
    with im.case("BTRFS-VAL-SYMLINK-003", "Keeps a target in a buffer of 255 or 2048 bytes and cuts it. Right: 4095 bytes, of numbered pieces."):
        im.ops("symlink", "/long", "".join(f"d{k:03}/segment{k:03}/" for k in range(256))[:4095].encode().hex())
    with im.case("BTRFS-VAL-XATTR-002", "Stops at the end of the leaf that holds the inode: a part of the attributes. Right: 60, over several leaves."):
        im.vm("touch", "@/many")
        for k in range(60):
            im.vm("setfattr", "-n", f"user.a{k:03}", "-v", f"{k:03}" + "x" * 997, "@/many")
    with im.case("BTRFS-VAL-XATTR-005", "Limits a value to a sector and cuts it, or gives an error. Right: 16220 bytes."):
        im.vm("touch", "@/big")
        im.ops("setxattr", "/big", b"user.big".hex(), "".join(f"v{k:06};" for k in range(2028))[:16220].encode().hex())


def rootdir():
    im = Image("btrfs-val-rootdir-lzo", ["--compress", "lzo"], size="128M", purpose="a volume that mkfs.btrfs filled from a folder: inline LZO data without the feature bit, and a link stored with a NUL")
    im.tree()
    with im.case("BTRFS-VAL-COMPRESS-009", "Chooses its decompressors by the feature bits, which do not name LZO here: the file is refused, or its stream returned. Right: 4000 bytes."):
        im.w("/i", 4000)
    with im.case("BTRFS-VAL-SYMLINK-002", "Takes the length from the inline item and returns the target with a NUL. Right: `target`."):
        im.w("/target", 40)
        im.vm("ln", "-s", "target", "@/link")

    im = Image("btrfs-val-compress-012", ["--compress", "zlib"], size="128M", purpose="a volume that mkfs.btrfs filled from a folder: a zlib extent that is longer than its data, and one that ends inside a sector")
    im.tree()
    with im.case("BTRFS-VAL-COMPRESS-012", "Reads at most ram_bytes of the stream, or refuses an extent that is longer than its data: the last 8 KiB are lost. Right: 136 KiB."):
        im.zeros("/f", "0:131072")
        im.w("/f", ranges=",".join(f"{o}:2048" for o in range(0, 131072, 4096)) + ",131072:8192", stream=1)


def explicit_holes():
    im = Image("btrfs-val-holes-explicit", ["-O", "^no-holes"], size="128M", purpose="holes that have an item of their own")
    with im.case("BTRFS-VAL-EXTENT-009", "Maps address 0 through the chunks: an error, as no chunk holds it. Right: zeros.", forms=["ext.holes=1 & inode.size=73728", "ext.holes=1 & inode.size=139264", "ext.holes=1 & inode.size=1048576"]):
        im.w("/start", ranges="65536:8192")
        im.w("/middle", ranges="0:65536,131072:8192")
        im.w("/end", 8192)
        im.vm("truncate", "-s", 1 << 20, "@/end")
    with im.case("BTRFS-VAL-EXTENT-014", "Tests address plus offset for 0, or bounds the offset by the length on the disk, and returns foreign bytes or an error behind 68 KiB. Right: zeros."):
        im.vm("truncate", "-s", 1 << 20, "@/h")
        im.sync()
        im.w("/h", ranges="65536:4096")
        im.sync()


def checksums():
    for name, cid, wrong in (("xxhash", "BTRFS-VAL-CSUM-002", "4 bytes for each checksum, or CRC-32C"), ("sha256", "BTRFS-VAL-CSUM-003", "less than 32 bytes for each checksum, or another algorithm"),
                             ("blake2", "BTRFS-VAL-CSUM-004", "SHA-256, which is as long, or BLAKE2b with a key or of 64 bytes cut to 32")):
        im = Image(cid.lower(), ["--csum", name], size="128M", purpose=f"checksums of the type {name}")
        with im.case(cid, f"Takes {wrong}, and refuses the volume or sound data. Right: both files read.", forms=["ext.inline & inode.size=100"]):
            im.w("/data.bin", 1 << 20)
            im.w("/small.txt", 100)
            im.sync()


def small_nodes():
    im = Image("btrfs-val-nodes-4k", ["-n", "4096"], purpose="nodes of 4096 bytes: a folder, a file and the checksums of an extent over many leaves")
    with im.case("BTRFS-VAL-CSUM-007", "Reads all checksums from the first item, over its end, or reports them missing. Right: 8 MiB."):
        im.w("/big.bin", 8 << 20)
        im.sync()
    with im.case("BTRFS-VAL-TREE-005", "Stops at the end of a leaf or of a node, or reads the next block on the disk: a part of the names. Right: 1600."):
        im.vm("mkdir", "@/d")
        im.vm("$FSOP", "fill", "@/d", "--count", 1600, "--name-len", 250, "--seed", "$SEED", "--identity-root", "/d")
    im.case("BTRFS-VAL-TREE-015", "Descends one level below the root node only and reads the key pointers of the nodes of level 1 as items: names are missing or garbage. Right: all 1600 names of d.", root=True)    # the same folder gives the tree its second level of nodes
    with im.case("BTRFS-VAL-TREE-006", "Lands on the next leaf when it looks for an offset inside an extent whose item is the last of its leaf: zeros or an error. Right: 8 KiB at each multiple of 16 KiB."):
        im.w("/big", ranges=",".join(f"{k << 14}:8192" for k in range(150)))
        im.sync()


def mixed():
    im = Image("btrfs-val-mixed-small", ["-O", "mixed-bg"], size="32M", purpose="data and metadata in one kind of block group, on a device without a copy of the super block")
    with im.case("BTRFS-VAL-CHUNK-006", "Expects one type bit in a chunk and finds no chunk for metadata. " + "Right: files and tree blocks out of the same chunks."):
        simple_files(im)
    im.case("BTRFS-VAL-SUPER-009", "Reads the copy at 64 MiB, which lies behind the end of the device, and does not open the volume. Right: the primary alone.", root=True)


def verity():
    im = Image("btrfs-val-verity-files", size="128M", purpose="a file with fs-verity, and one whose verity was never finished: its half built tree would refuse the sound data")
    for cid, shows in (("BTRFS-VAL-VERITY-001", "Refuses the unknown items or the feature bit, or adds the hash tree to the contents. Right: 1 MiB."),
                       ("BTRFS-VAL-VERITY-002", "Decides by the items that the file has verity and tests it with the unfinished tree: an error for sound data. Right: an ordinary file of 1 MiB.")):
        with im.case(cid, shows):
            im.w("/v", 1 << 20)
            im.sync()
            im.vm("$FSOP", "verity", "@/v")
    p = "path /cases/BTRFS-VERITY-002/v"
    with im.case("BTRFS-VAL-VERITY-002", root=True):
        im.ed(f"inode of {p}", "ro_flags@68", "u32 0", "(261, 37, 0) of tree 5", "root hash@0", "00 x 32")
        im.ed("insert (-5,48,261) of tree 5", "00 x 0")


large_items()
rootdir()
explicit_holes()
checksums()
small_nodes()
mixed()
verity()
