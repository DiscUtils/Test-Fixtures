"""Cross-check this provider inventory with ntfs-3g and emit one TSV row per slot."""
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import re
import struct
import subprocess
import sys
import tempfile


def require(condition, message):
    if not condition:
        raise ValueError(message)


def tool(*args):
    return subprocess.check_output(args, env={**os.environ, "LC_ALL": "C"})


def load(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def check_image(image, expected_length):
    with image.open("rb") as src:
        require(src.read(8) == b"vhdxfile", f"{image}: not a VHDX")
        src.seek(0)
        digest = hashlib.file_digest(src, "sha256").hexdigest()
    length = image.stat().st_size
    pointer = tool("git", "show", f"HEAD:{image.as_posix()}").decode().splitlines()
    require(f"oid sha256:{digest}" in pointer and f"size {length}" in pointer,
            f"{image}: LFS object mismatch")
    manifest = load(image.with_suffix(".manifest.json"))
    if manifest["image"] == image.name:
        declared = manifest["imageSha256"], manifest["imageLength"]
    else:
        conversion = load(image.with_suffix(".json"))
        declared = conversion["vhdxSha256"], conversion["vhdxLength"]
    require(declared[0].lower() == digest and declared[1] == length == expected_length,
            f"{image}: manifest or conversion sidecar mismatch")
    return manifest


def data_prefix_offset(raw, inode, length, cluster_size):
    # For these fixtures the first data run contains the complete prefix.
    runs = tool("ntfscluster", "-I", str(inode), raw).decode()
    match = re.search(r"0x80 - non-resident\s+VCN\s+LCN\s+Length\s+0\s+(\d+)\s+(\d+)", runs)
    require(match and int(match[2]) * cluster_size >= length, "Prefix spans multiple runs")
    return int(match[1]) * cluster_size


def fixed_prefix(raw, inode, length):
    # ntfscat restores the sector tails. Stop after the mirrored span of the MFT.
    with tempfile.TemporaryFile() as errors, subprocess.Popen(
        ["ntfscat", "-i", str(inode), raw], stdout=subprocess.PIPE, stderr=errors
    ) as reader:
        prefix = reader.stdout.read(length)
        reader.stdout.close()
        if len(prefix) != length:
            reader.wait()
            errors.seek(0)
            raise ValueError(f"Short ntfscat read of inode {inode}: {errors.read(1024)!r}")
    return prefix


def crosscheck(raw, result):
    info = tool("ntfsinfo", "-m", "-i", "1", raw).decode()
    fields = {
        "Volume Flags": int(result["volumeFlags"]), "Sector Size": result["SectorSize"],
        "Cluster Size": result["ClusterSize"], "MFT Record Size": result["recordSize"],
        "Index Block Size": result["indexBlockSize"], "FILE_MFTMirr Size": len(result["records"]),
    }
    for label, expected in fields.items():
        match = re.search(rf"^\s*{label}:\s*(\S+)", info, re.M)
        require(match and int(match[1], 0) == expected, label)
    require(f'Volume Version: {result["ntfsVersion"]}' in info, "NTFS version")
    data = info.split("Dumping attribute $DATA (0x80)")[-1]
    for label, key in [("Data", "logical"), ("Initialized", "initialized"), ("Allocated", "allocated")]:
        match = re.search(rf"^\s*{label} size:\s*(\d+)", data, re.M)
        require(match and int(match[1]) == result[key], label + " size")

    length, stride = result["logical"], result["recordSize"]
    bitmap = tool("ntfscat", "-a", "0xb0", "-i", "0", raw)
    for inode, side in [(0, "primary"), (1, "mirror")]:
        offset = data_prefix_offset(raw, inode, length, result["ClusterSize"])
        fixed = fixed_prefix(raw, inode, length)
        with raw.open("rb") as src:
            src.seek(offset)
            for record in result["records"]:
                slot, observation = record["slot"], record[side]
                blob = src.read(stride)
                require(hashlib.sha256(blob).hexdigest() == observation["rawSha256"],
                        f"{side} {slot}: raw SHA-256")
                if inode == 0:
                    allocated = bool(bitmap[slot // 8] & (1 << (slot % 8)))
                    require(allocated == (observation["state"] == "in use"), f"{slot}: MFT bitmap")
                if observation["state"] == "zero":
                    require(not any(blob), f"{side} {slot}: zero slot")
                    continue
                restored = bytearray(fixed[slot * stride:(slot + 1) * stride])
                usa, count = struct.unpack_from("<HH", restored, 4)
                restored[usa:usa + count * 2] = bytes(count * 2)
                require(hashlib.sha256(restored).hexdigest() == observation["normalizedSha256"],
                        f"{side} {slot}: fixup-restored SHA-256")


def survey(dll):
    provider = Path("dataset/ntfs")  # run from the Test-Fixtures repository root
    writer = csv.writer(sys.stdout, delimiter="\t", lineterminator="\n")
    writer.writerow(["image", "slot", "primary_names", "mirror_names", "primary_state", "mirror_state",
                     "raw_equal", "fixed_equal", "usa_masked_equal", "used_equal", "primary_seq",
                     "mirror_seq", "primary_lsn", "mirror_lsn", "primary_usa", "mirror_usa"])
    for entry in load(provider / "manifest.json")["files"]:
        image = provider / entry["path"].replace("\\", "/")
        # Paired F19 runs carry Windows capture receipts and are checked by analyze_run.py.
        if image.suffix.lower() != ".vhdx" or image.is_relative_to(provider / "mft-mirror"):
            continue
        manifest = check_image(image, entry["length"])
        with tempfile.TemporaryDirectory() as scratch:
            raw = Path(scratch) / "partition.raw"
            result = json.loads(tool("dotnet", dll, image, "--export-partition", raw))
            require(result["recordSize"] == manifest["bytesPerFileRecord"] and
                    result["ClusterSize"] == manifest["clusterSize"], "Format geometry")
            require(result["volumeSerial"].lower() in manifest["ntfsInfo"].lower(), "Volume serial")
            crosscheck(raw, result)
        for record in result["records"]:
            p, m = record["primary"], record["mirror"]
            equal = [record[k] for k in ("rawEqual", "fixedEqual", "normalizedEqual", "usedEqual")]
            writer.writerow([image.name, record["slot"], " | ".join(p["names"]), " | ".join(m["names"]),
                             p["state"], m["state"], *equal, p["sequence"], m["sequence"],
                             p["lsn"], m["lsn"], p["usa"], m["usa"]])
        print(f'{image.name}: {len(result["records"])} slots verified', file=sys.stderr)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dll", help="Path to the built MirrorInspect.dll")
    survey(parser.parse_args().dll)
