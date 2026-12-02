"""Verify the bounded F19 run and compare its observed edges, including any control sibling."""
import argparse
import hashlib
import json
import re
from pathlib import Path
import subprocess
import sys
import tempfile

from analyze_run import write_comparison
from compare_snapshots import compare, load, require, validate
from verify_inventory import crosscheck

BASE = "win-build26100-512e-64k-00-format-0f436ffd81ae4c21865e876b83904069"
SHA = "95fa6b114622b18e3122e1a2ed98e308bf265661b45e11439d7fbdb0d19cce39"
SEED = hashlib.sha256(bytes.fromhex("112233")).hexdigest()
OVERWRITE = hashlib.sha256(bytes.fromhex("aabbcc")).hexdigest()
PARENTS = {"pressure": "format", "pressure-control": "pressure", "pressure-overwrite": "pressure"}


def verify_image(dll, receipt, image, view, independent):
    with image.open("rb") as src:
        require(image.stat().st_size == receipt["imageLength"] and
                hashlib.file_digest(src, "sha256").hexdigest() == receipt["imageSha256"].lower(),
                f"{image}: length or SHA-256 mismatch")
    fresh = json.loads(subprocess.check_output(["dotnet", dll, image, "--pressure"]))
    require(fresh == view, f"{image}: offline inspection differs")
    if independent:
        with tempfile.TemporaryDirectory() as tmp:
            raw = Path(tmp) / "partition.raw"
            subprocess.run(["dotnet", dll, image, "--export-partition", raw], stdout=subprocess.DEVNULL, check=True)
            crosscheck(raw, view)


def check_view(meta, view):
    validate(view)
    g = meta["guest"]
    require(meta["image"] == meta["observationId"] + ".vhdx" == view["image"] and
            Path(meta["image"]).name == meta["image"] and meta["imageLength"] == view["fileBytes"],
            "Image name/length mismatch")
    require(g["status"] == "success" and g["cleanDismount"] and g["dirtyBefore"] == g["dirtyBeforeDismount"] == 0
            and not view["volumeFlags"] & 1 and view["journalStatus"] in ("Clean", "NothingToReplay"),
            "Unsuitable checkpoint")
    require(g["partitionGuid"].lower() == "{49fbb73e-f598-4fa5-9c9a-fbc93cc848a3}" and
            g["volumeSerial"] == view["volumeSerial"] == "0x9C7011B47011965C" and
            g["windows"]["BuildNumber"] == "26100" and g["windowsUpdateRevision"] == 33822 and
            g["ntfsDriver"] == "10.0.26100.1 (WinBuild.160101.0800)", "Unexpected volume or build")
    require(meta["requested"] == dict(capacity=2**30, logical=512, physical=4096, cluster=65536) and
            (view["diskBytes"], view["LogicalSectorSize"], view["PhysicalSectorSize"], view["SectorSize"],
             view["ClusterSize"], view["recordSize"], view["indexBlockSize"]) ==
            (2**30, 512, 4096, 512, 65536, 1024, 4096) and
            view["allocated"] == view["logical"] == view["initialized"] == 65536, "Unexpected geometry")
    bits = view["pressure"]["primaryAllocated"]
    require(len(bits) == 64 and all(b == (r["primary"]["state"] == "in use")
                                    for b, r in zip(bits, view["records"], strict=True)), "Bitmap/FILE disagreement")


def check_target(view, target, digest):
    slot = target["slot"]
    require(16 <= slot <= 23, "Target outside low range")
    record = view["records"][slot]["primary"]
    require(view["pressure"]["primaryAllocated"][slot] and record["flags"] & 3 == 1 and
            int(record["baseRef"], 16) == 0 and record["sequence"] == target["sequence"] and
            target["leaf"].lower() in [n.lower() for n in record["names"]] and
            int(target["fileId"], 16) == record["sequence"] << 48 | slot and
            [a["valueSha256"] for a in record["attributes"] if a["type"] == 128 and a["name"] == ""
             and a["resident"]] == [digest], "Offline ordinary target proof failed")


def mft_links(view):
    rows = []
    base = view["records"][0]["primary"]
    for rec in view["records"][12:16]:
        slot, entry = rec["slot"], rec["primary"]
        forward = [ref for ref in view["pressure"]["mftAttributeList"] if ref["slot"] == slot]
        base_ref = int(entry["baseRef"] or "0", 16)
        if forward or (base_ref and base_ref & ((1 << 48) - 1) == 0):
            matches = [ref for ref in forward if ref["sequence"] == entry["sequence"] and
                       any(all(ref[k] == attr[k] for k in ("id", "type", "name")) for attr in entry["attributes"])]
            verified = (view["pressure"]["primaryAllocated"][slot] and base_ref != 0 and
                        base_ref == base["sequence"] << 48 and bool(matches) and len(matches) == len(forward))
            rows.append(dict(slot=slot, baseRef=entry["baseRef"], forward=forward, verified=verified))
    return rows


def assessment(row):
    p, m = row["primary"], row["mirror"]
    semantic = p["attributeChanges"] or set(p["header"]) & {"state", "baseRef", "flags", "sequence", "names"}
    if not semantic:
        return ("inspect changed used bytes" if p["usedChanged"] else "no demonstrated meaningful primary change")
    if (m["usedChanged"] or m["kind"] == "zero/FILE transition") and row["finalEqual"]["used"]:
        return "meaningful primary change followed in mirror used bytes"
    if not row["finalEqual"]["used"] and m["kind"] in (
            "unchanged", "fixup serialization only", "trailing slack (possibly also USA)"):
        return "meaningful primary change with stale mirror contents"
    return "inspect partial, divergent or pre-existing mirror contents"


def canonical_guest_times(value):
    # PowerShell can trim trailing fractional zeros when sealing the guest log.
    # Preserve all significant 100 ns digits and compare every other field verbatim.
    if isinstance(value, list):
        return [canonical_guest_times(item) for item in value]
    if isinstance(value, dict):
        return {key: re.sub(r"(\.\d*?)0+Z$", r"\1Z", item).replace(".Z", "Z")
                if key in ("utc", "startedUtc", "finishedUtc") and isinstance(item, str)
                else canonical_guest_times(item) for key, item in value.items()}
    return value


def analyze(args):
    folder, out = args.capture, args.output
    require(not (args.measurements_only and args.ntfs_3g), "Independent checks require image bytes")
    baseline = load(args.baseline)
    run = load(folder / "pressure-run.json")
    require(run["baseline"] == baseline["observationId"] == BASE and
            run["baselineSha256"].lower() == baseline["imageSha256"].lower() == SHA, "Wrong format baseline")
    require("error" not in run, f"Failed execution: {run.get('error')}. Preserve diagnostic output.")
    before = load(folder / "baseline.inspect.json")
    check_view(baseline, before)
    verify_image(args.dll, baseline, args.baseline.parent / baseline["image"], before, args.ntfs_3g)
    require(len(run["stages"]) <= run["limits"]["checkpoints"] <= 3, "Checkpoint budget mismatch")
    captures = {"format": (baseline, before)}
    edges = []
    target = None
    for stem in run["stages"]:
        require(isinstance(stem, str) and Path(stem).name == stem, "Invalid stage name")
        side = load(folder / (stem + ".mirror.json"))
        guest = side["guest"]
        stage = guest["stage"]
        require(stem == side["observationId"] and stage in PARENTS and stage not in captures, "Unexpected stage")
        parent = PARENTS[stage]
        source, _ = captures[parent]
        require(side["sourceObservationId"] == source["observationId"] and
                side["sourceSha256"].lower() == source["imageSha256"].lower(), "Invalid source edge")
        job = load(folder / (guest["id"] + ".job.json"))
        require(canonical_guest_times(load(folder / (guest["id"] + ".result.json"))) == canonical_guest_times(guest)
                and job["id"] == guest["id"]
                and job["stage"] == stage and job["sourceObservationId"] == source["observationId"]
                and job["sourceSha256"].lower() == source["imageSha256"].lower() and job["pressureLimits"] == run["limits"], "Guest result or job mismatch")
        view = load(folder / (stem + ".inspect.json"))
        check_view(side, view)
        if not args.measurements_only:
            verify_image(args.dll, side, folder / side["image"], view, args.ntfs_3g)
        captures[stage] = (side, view)
        edges.append((parent, stage))
        if stage == "pressure":
            target = guest["target"]
            log = guest["pressure"]
            require(log["stop"] == run["stop"] and log["limits"] == run["limits"] and
                    len(log["files"]) <= log["created"] <= run["limits"]["files"] and
                    log["fillerAllocated"] <= run["limits"]["fillerMiB"] * 2**20, "Workload stop/budget mismatch")
        completed_write = stage == "pressure-overwrite" and guest["overwriteStop"] == "written"
        if target and (stage != "pressure-overwrite" or completed_write):
            check_target(view, target, OVERWRITE if completed_write else SEED)
        if stage != "pressure":
            require(target and job["sourceTarget"] == target, "Missing common target")
        if stage == "pressure-overwrite":
            require((not completed_write or guest["target"]["fileId"] == target["fileId"]) and "pressure-control" in captures,
                    "Unmatched overwrite")
            edges.append(("pressure-control", stage))
    require({p.name for p in folder.glob("*.mirror.json")} == {s + ".mirror.json" for s in run["stages"]},
            "Unexpected or missing receipt")
    require((run["forks"] == "verified-control-and-overwrite") ==
            ("pressure-overwrite" in captures and captures["pressure-overwrite"][0]["guest"]["overwriteStop"] == "written"),
            "Sibling completion mismatch")
    out.mkdir()
    print("Capture:", run["stop"], "children:", run["forks"],
          "| Windows child measurements only" if args.measurements_only else "| independently re-read images")
    if "pressure" in captures:
        control_stem = "win-build26100-512e-64k-01-control-5aafeb5b193b495eaaadb4c73c130071"
        archived = load(args.baseline.parent / (control_stem + ".mirror.json"))
        require(archived["sourceObservationId"] == BASE and archived["sourceSha256"].lower() == SHA
                and archived["guest"]["stage"] == "control", "Archived format control source mismatch")
        control = load(args.baseline.parent / (control_stem + ".inspect.json"))
        require(control["image"] == archived["image"], "Archived control image mismatch")
        write_comparison(out, "archived-control-vs-pressure", compare(control, captures["pressure"][1]))
    for left, right in edges:
        report = compare(captures[left][1], captures[right][1])
        report["mftLinks"] = {s: mft_links(captures[s][1]) for s in (left, right)}
        report["lowSlots"] = [{"slot": row["slot"], "assessment": assessment(row),
                               "primaryBitBefore": captures[left][1]["pressure"]["primaryAllocated"][row["slot"]],
                               "primaryBitAfter": captures[right][1]["pressure"]["primaryAllocated"][row["slot"]],
                               "mirrorStateBefore": captures[left][1]["records"][row["slot"]]["mirror"]["state"]}
                              for row in report["records"][12:24]]
        write_comparison(out, left + "-to-" + right, report)
        print(left, "->", right, [(r["slot"], r["assessment"]) for r in report["lowSlots"]
                                 if r["assessment"] != "no demonstrated meaningful primary change"],
              "MFT links", report["mftLinks"][right])


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("dll", "baseline", "capture", "output"):
        p.add_argument(name, type=Path)
    p.add_argument("--measurements-only", action="store_true", help="use received child measurements without VHDX bytes")
    p.add_argument("--ntfs-3g", action="store_true", help="also cross-check each image through a temporary raw partition")
    try:
        analyze(p.parse_args())
    except (OSError, ValueError, KeyError, TypeError, subprocess.CalledProcessError) as e:
        sys.exit(f"Pressure verification failed: {e}")
