"""The base: what qemu-img makes by default, with the valid forms that it holds. No area's own: an area adds its cases with also() in its module, and nobody changes the disk."""
from designs import *
GEOMETRY = 130 * 16 * 63 * 512                 # 67092480: 16 KiB less than the disk
base("vmdk-val-sparse", ("create", "disk.vmdk", 64 * M, SPARSE, None),
     ("write", "disk.vmdk", [(128 * K, 64 * K, "/image"), (0, 64 * K, "/image"), (M, 64 * K, "/image"), (GEOMETRY, 16 * K, "/image")]))
def sparse(files):
    i = files["disk.vmdk"]
    assert i.get(0, 4) == b"KDMV" and f.key(i, "createType") == "monolithicSparse" and 'RW 131072 SPARSE "disk.vmdk"' in f.text(i)     # DESCRIPTOR-003
    assert f.key(i, "parentCID") == "ffffffff" and "parentFileNameHint" not in f.text(i)                                                # CHAIN-001
    assert [f.gte(i, g) for g in (2, 0, 16, 1023)] == [128, 256, 384, 512] and f.gte(i, 1) == f.gte(i, 3) == 0                          # GRAIN-006, GRAIN-001
    assert [f.key(i, "ddb.geometry." + k) for k in ("cylinders", "heads", "sectors")] == ["130", "16", "63"]                            # DESCRIPTOR-006
fix("vmdk-val-sparse", ["VMDK-VAL-CHAIN-001", "VMDK-VAL-DESCRIPTOR-003", "VMDK-VAL-DESCRIPTOR-006", "VMDK-VAL-GRAIN-001", "VMDK-VAL-GRAIN-006"], {"disk.vmdk": "image"},
    Disk(64 * M).put(0, 64 * K).put(128 * K, 64 * K).put(M, 64 * K).put(GEOMETRY, 16 * K), sparse,
    {"VMDK-VAL-CHAIN-001": "any_parent_cid", "VMDK-VAL-DESCRIPTOR-003": "text_file_only", "VMDK-VAL-DESCRIPTOR-006": "size_from_geometry", "VMDK-VAL-GRAIN-001": "zero_is_sector", "VMDK-VAL-GRAIN-006": "grains_in_order"})
