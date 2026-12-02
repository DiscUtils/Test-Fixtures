"""Verify one F19 run, inspect its sealed images, and compare each child to its actual source."""
import argparse
from contextlib import redirect_stdout
from datetime import datetime, timedelta
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from compare_snapshots import compare, load, require, table, validate
from verify_inventory import crosscheck

PARENT = {"format": None, "control": "format", "root": "format", "security": "format",
          "seed": "format", "seed-control": "seed", "ordinary": "seed"}


def save(path, data):
    with path.open("x", encoding="utf-8") as out:
        json.dump(data, out, indent=2)
        out.write("\n")


def inspect(dll, folder, out, independent):
    observations = {}
    paths = sorted(folder.glob("*.mirror.json"))
    require(paths, f"No sealed observations in {folder}")
    for path in paths:
        side = load(path)
        guest = side["guest"]
        stage = guest["stage"]
        stem = path.name.removesuffix(".mirror.json")
        require(stem == side["observationId"] and side["image"] == stem + ".vhdx", f"{path}: name mismatch")
        require(stage in PARENT and stage not in observations, f"Unexpected or duplicate stage: {stage}")
        require(guest["status"] == "success" and guest["cleanDismount"] is True, f"Failed checkpoint: {stage}")
        image = folder / side["image"]
        require(image.stat().st_size == side["imageLength"], f"{image}: length mismatch")
        with image.open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
        require(digest == side["imageSha256"].lower(), f"{image}: SHA-256 mismatch")
        with tempfile.TemporaryDirectory() as scratch:
            cmd = ["dotnet", dll, image]
            raw = Path(scratch) / "partition.raw"
            if independent:
                cmd.extend(["--export-partition", raw])
            obs = json.loads(subprocess.check_output(cmd))
            validate(obs)
            save(out / (stem + ".inspect.json"), obs)
            if independent:
                crosscheck(raw, obs)
        require(guest["volumeSerial"].lower() == obs["volumeSerial"].lower(), f"{stage}: volume serial mismatch")
        req = side["requested"]
        for key, values in {
            "diskBytes": (req["capacity"], guest["disk"]["Size"]),
            "LogicalSectorSize": (req["logical"], guest["disk"]["LogicalSectorSize"]),
            "PhysicalSectorSize": (req["physical"], guest["disk"]["PhysicalSectorSize"]),
            "SectorSize": (guest["ntfsSectorSize"],), "ClusterSize": (req["cluster"], guest["clusterSize"]),
            "recordSize": (guest["recordSize"],)
        }.items():
            require(all(v == obs[key] for v in values), f"{stage}: {key} mismatch")
        require(not obs["volumeFlags"] & 1 and obs["journalStatus"] in ("Clean", "NothingToReplay"),
                f"{stage}: offline flags/journal unsuitable for ordinary comparison; inspect the saved JSON")
        observations[stage] = (side, obs)
    require(set(observations) == PARENT.keys(), f"Missing stages: {sorted(PARENT.keys() - observations.keys())}")
    return observations


def analyze(obs, out):
    baseline, _ = obs["format"]
    require(baseline["sourceObservationId"] is None and baseline["sourceSha256"] is None, "Baseline has a source")
    for stage, parent in PARENT.items():
        if parent is None:
            continue
        side, final = obs[stage]
        source, before = obs[parent]
        require(side["sourceObservationId"] == source["observationId"]
                and side["sourceSha256"].lower() == source["imageSha256"].lower()
                and side["guest"]["partitionGuid"] == source["guest"]["partitionGuid"],
                f"{stage}: source identity/hash/partition mismatch")
        guest, source_guest = side["guest"], source["guest"]
        for key in ("Caption", "BuildNumber", "Version"):
            require(guest["windows"][key] == source_guest["windows"][key], f"{stage}: changed Windows {key}")
        for key in ("windowsUpdateRevision", "ntfsDriver"):
            require(guest[key] == source_guest[key], f"{stage}: changed {key}")
        report = compare(before, final)
        if stage in ("root", "security", "seed", "ordinary"):
            target = side["guest"]["target"]
            slot = target["slot"]
            require(0 <= slot < len(report["records"]), f"{stage}: target outside initialized mirror")
            if stage in ("seed", "ordinary"):
                require(24 <= slot and side["initializedSlotsInput"] == len(final["records"]),
                        f"{stage}: initialized range mismatch")
                entry = final["records"][slot]["primary"]
                require(entry["state"] == "in use" and entry["sequence"] == target["sequence"]
                        and "f19-target.bin" in [n.lower() for n in entry["names"]],
                        f"{stage}: target name, sequence or allocation mismatch")
                if stage == "ordinary":
                    require(target["fileId"] == source["guest"]["target"]["fileId"], "Ordinary file ID changed")
            else:
                require(slot == {"root": 5, "security": 9}[stage], f"{stage}: unexpected target")
            row = report["records"][slot]
            target_result = "inconclusive: intended primary FILE change unconfirmed"
            changes = row["primary"]["attributeChanges"]
            confirmed = bool(changes)
            if stage == "ordinary":
                payloads = (bytes.fromhex("112233"), bytes.fromhex("aabbcc"))
                hashes = [hashlib.sha256(payload).hexdigest() for payload in payloads]
                confirmed = any(all(c[k] and c[k]["resident"] and c[k]["type"] == 0x80 and c[k]["name"] == ""
                                    and c[k]["valueSha256"] == digest
                                    for k, digest in zip(("before", "after"), hashes)) for c in changes)
            elif stage == "root":
                ticks = ((datetime(2001, 2, 3, 4, 5, 6) - datetime(1601, 1, 1)) // timedelta(microseconds=1)) * 10
                confirmed = any(c["before"] and c["after"] and c["after"]["type"] == 0x10
                                and c["after"]["standardInfoWriteTime"] == ticks
                                and c["before"]["standardInfoWriteTime"] != ticks for c in changes)
            elif stage == "security":
                confirmed = any((c["after"] or c["before"])["name"] in ("$SDS", "$SII", "$SDH") for c in changes)
            if confirmed and (row["primary"]["usedChanged"] or row["primary"]["allocation"] == "allocated"):
                mirror_gained_file = before["records"][slot]["mirror"]["state"] == "zero" and row["mirror"]["rawChanged"]
                if (row["mirror"]["usedChanged"] or mirror_gained_file) and row["finalEqual"]["used"]:
                    target_result = "primary attributes changed; mirror followed in used bytes"
                elif not row["mirror"]["rawChanged"]:
                    target_result = "primary attributes changed; mirror stayed byte-identical to source"
                else:
                    target_result = "primary attributes changed; inspect partial or divergent mirror delta"
            report["target"] = {"slot": slot, "assessment": target_result}
            control = "seed-control" if parent == "seed" else "control"
            report["target"]["controlStage"] = control
            report["target"]["controlDelta"] = compare(before, obs[control][1])["records"][slot]
            print(f"{parent} -> {stage}, slot {slot}: {target_result}")
        changes = [r["slot"] for r in report["records"] if r["primary"]["rawChanged"] or r["mirror"]["rawChanged"]]
        print(f"{parent} -> {stage}: slots with any raw delta = {changes}")
        write_comparison(out, f"{parent}-to-{stage}", report)
        if "target" in report:
            control = report["target"]["controlStage"]
            write_comparison(out, f"{control}-vs-{stage}", compare(obs[control][1], final))


def write_comparison(out, name, report):
    save(out / f"{name}.json", report)
    with (out / f"{name}.txt").open("x", encoding="utf-8") as f, redirect_stdout(f):
        table(report)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dll", type=Path)
    parser.add_argument("images", type=Path, help="directory containing one seven-observation run")
    parser.add_argument("output", type=Path, help="new directory for inspection and comparison reports")
    parser.add_argument("--ntfs-3g", action="store_true", help="independently cross-check each temporary partition export")
    args = parser.parse_args()
    try:
        args.output.mkdir()
        analyze(inspect(args.dll.resolve(), args.images, args.output, args.ntfs_3g), args.output)
    except (OSError, ValueError, KeyError, TypeError, subprocess.CalledProcessError) as e:
        sys.exit(f"Experiment verification failed: {e}")
