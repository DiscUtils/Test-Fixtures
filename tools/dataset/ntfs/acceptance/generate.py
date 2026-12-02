"""Generate and independently verify one disposable F19 native acceptance image on Linux."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

here = Path(__file__).resolve().parent
fixtures = here.parents[3]
sys.dont_write_bytecode = True
sys.path.insert(0, str(here.parent / "MirrorInspect"))
from verify_inventory import crosscheck, load, require, tool


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def generate(disc, out, work):
    # Build the checkout identified in the manifest, using its restored dependencies.
    subprocess.run(["git", "-C", disc, "diff", "--quiet", "HEAD", "--", "Library"], check=True)
    revision = tool("git", "-C", disc, "rev-parse", "HEAD").decode().strip()
    for project in ("DiscUtils.Ntfs", "DiscUtils.Vhdx"):
        subprocess.run(["dotnet", "build", disc / "Library" / project, "-c", "Debug", "-f",
                        "net10.0", "--no-restore"], check=True)
    binaries = disc / "Library/Debug/net10.0"
    refs = work / "refs"
    refs.mkdir()
    for name in ("DiscUtils.Ntfs", "DiscUtils.Core", "DiscUtils.Streams", "DiscUtils.Vhdx"):
        shutil.copyfile(binaries / (name + ".dll"), refs / (name + ".dll"))
    deps = load(binaries / "DiscUtils.Ntfs.deps.json")
    target = deps["targets"][deps["runtimeTarget"]["name"]]
    pkg = next(k for k in target if k.startswith("LTRData.Extensions/"))
    runtime = next(iter(target[pkg]["runtime"]))
    packages = Path(os.environ.get("NUGET_PACKAGES", Path.home() / ".nuget/packages"))
    shutil.copyfile(packages / deps["libraries"][pkg]["path"] / runtime, refs / Path(runtime).name)
    empty = work / "empty"
    empty.mkdir()
    for project in (here / "Acceptance.csproj", here.parent / "MirrorInspect/MirrorInspect.csproj"):
        subprocess.run(["dotnet", "build", project, "-c", "Release", "--artifacts-path", work,
                        f"-p:RestoreSources={empty}", f"-p:DiscUtilsBin={refs}"], check=True)

    group = fixtures / "dataset/ntfs/mft-mirror/windows-server-2025/512e-64k"
    source = group / "win-build26100-512e-64k-00-format-0f436ffd81ae4c21865e876b83904069.vhdx"
    receipt = load(source.with_suffix(".mirror.json"))
    digest = sha(source)
    require(digest.upper() == receipt["imageSha256"] and source.stat().st_size == receipt["imageLength"],
            "Native format receipt mismatch")
    image = out / "F19-acceptance.vhdx"
    inspector = work / "bin/MirrorInspect/release/MirrorInspect.dll"
    before = json.loads(tool("dotnet", inspector, source))
    expected = json.loads(tool("dotnet", work / "bin/Acceptance/release/Acceptance.dll", source, image))
    raw = work / "partition.raw"
    after = json.loads(tool("dotnet", inspector, image, "--export-partition", raw))
    for field in ("diskBytes", "FirstSector", "LastSector", "volumeSerial", "SectorSize", "ClusterSize",
                  "recordSize", "logical", "allocated", "initialized", "volumeFlags"):
        require(after[field] == before[field], field)
    require((after["volumeFlags"] & 1) == 0 and after["journalStatus"] == "Clean", "Dirty derived volume")
    tool("ntfs-3g.probe", "--readwrite", raw)
    crosscheck(raw, after)
    names = sorted(n for n in tool("ntfsls", "-p", "/crosscheck", raw).decode().splitlines() if n != ".")
    require(names == [f["name"] for f in expected["files"]], "ntfsls directory contents")
    for item in expected["files"]:
        data = tool("ntfscat", raw, "/crosscheck/" + item["name"])
        require(len(data) == item["length"] and hashlib.sha256(data).hexdigest().upper() == item["sha256"],
                item["name"])
    info = tool("ntfsinfo", "-F", "/crosscheck/f140", raw).decode()
    require(re.search(r"Dumping attribute \$DATA[^\n]*\n\s*Resident:\s*Yes", info), "f140 resident data")
    require(tool("ntfscat", raw, "/crosscheck/f140") == bytes.fromhex("0a141e"), "f140 payload")

    changed, meaningful, mirrored = [], [], []
    for old, new in zip(before["records"], after["records"], strict=True):
        i = new["slot"]
        primary_changed = old["primary"]["rawSha256"] != new["primary"]["rawSha256"]
        if primary_changed:
            changed.append(i)
        if old["primary"]["attributes"] != new["primary"]["attributes"]:
            meaningful.append(i)
        if old["mirror"]["rawSha256"] != new["mirror"]["rawSha256"]:
            mirrored.append(i)
        if primary_changed and i < 16:
            require(new["rawEqual"], f"Mirror {i} does not match primary")
        else:
            require(i not in mirrored, f"Unrelated mirror {i} changed")
    require({5, 9} <= set(meaningful), "Missing root or security metadata changes")
    def attribute(snapshot, slot, kind, name):
        return next(a for a in snapshot["records"][slot]["primary"]["attributes"]
                    if a["type"] == kind and a["name"] == name)
    root_time = attribute(after, 5, 0x10, "")["standardInfoWriteTime"]
    epoch = datetime(1601, 1, 1, tzinfo=timezone.utc)
    stamp = datetime.fromisoformat(expected["rootWriteUtc"].replace("Z", "+00:00"))
    require(root_time == int((stamp - epoch).total_seconds()) * 10_000_000 and
            root_time != attribute(before, 5, 0x10, "")["standardInfoWriteTime"], "Root FILETIME")
    require(attribute(before, 9, 0x80, "$SDS") != attribute(after, 9, 0x80, "$SDS"), "$Secure:$SDS")
    require(sha(source) == digest, "Source image hash changed")
    manifest = dict(schema=1, discUtilsCommit=revision, ntfsDllSha256=sha(refs / "DiscUtils.Ntfs.dll"),
                    source=str(source.relative_to(fixtures)), sourceSha256=digest, image=image.name,
                    imageLength=image.stat().st_size, imageSha256=sha(image), container=receipt["container"],
                    diskUniqueId=receipt["guest"]["disk"]["UniqueId"], volumeSerial=after["volumeSerial"],
                    clusterSize=after["ClusterSize"], recordSize=after["recordSize"], rootFileTime=str(root_time),
                    expected=expected, linuxVerification=dict(journal=after["journalStatus"],
                    volumeFlags=after["volumeFlags"], standalone=True, inactiveContainerLog=True,
                    probeExit=0, ntfs3gVerifiedFiles=len(names), residentF140Hex="0a141e",
                    slotsCompared=len(after["records"]), primaryBytesChanged=changed,
                    primaryAttributesChanged=meaningful, mirrorBytesChanged=mirrored))
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("discutils", type=Path)
    parser.add_argument("new_output_directory", type=Path)
    args = parser.parse_args()
    args.new_output_directory.mkdir(exist_ok=False)
    with tempfile.TemporaryDirectory(prefix="f19-acceptance-") as directory:
        generate(args.discutils.resolve(), args.new_output_directory.resolve(), Path(directory))
