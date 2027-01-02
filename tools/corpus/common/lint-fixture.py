#!/usr/bin/env python3
"""Lint fixtures against fixture.md and the sidecar schemas (schemas/ at the top of the repository).

Usage:
    python tools/corpus/common/lint-fixture.py images/<format>|images/<format>/<slug>.manifest.json ... [--rules catalog/<fmt>/rules.md]
           [--root .] [--schemas DIR] [--report FILE] [--verbose]

A target is a fixture folder (every fixture in it: one is identified by a <slug>.manifest.json or <slug>.build.json) or one manifest
or build record. The format is the folder's name. --rules is the catalog's rules.md whose "Scoped view keys" table is the registry
(default <root>/catalog/<format>/rules.md); --schemas is the folder of the schemas (default: schemas/ of this tool's checkout).
Schema checks need the jsonschema package: without it they are skipped and the output line says so once; every other check runs.

Per fixture [code]:
  slug-rule                                   the slug rule (fixture.md section 1)
  slug-case                                   a fixture whose log aims at a broken case aims at no other, and has its name in lower case as the slug
  fixture-mismatch, catalog-mismatch          every file names its fixture: the JSON sidecars' `fixture` (and `catalog`, the
                                              folder's name), the view's first line `fixture`, the dump's first line
                                              `# fixture: <slug>`, each equal to the slug of the file name
  unknown-file                                a file starting with the slug that is not one of the known names (section 2)
  manifest-missing/-json/-schema, build-missing/-json/-schema, tally-missing/-json/-schema, keys-json/-schema
                                              the JSON sidecars against the schema their `$schema` names, which must be the
                                              schema of their kind
  shared-image                                an image another fixture owns (its slug starts the file name): the owner's manifest
                                              is beside this one and lists the file with the same bytes and sha256
  keys-name, keys-missing, keys-unlisted      a view's `keys` names <slug>.keys.json, which is beside the manifest; a keys file no
                                              view names
  image-/view-/dump-/tally-missing, -bytes, -sha256, image-container, full-path, zst-read, published-bytes,
  published-sha256
                                              verify-manifest.py's checks (the one implementation): each image of the manifest is
                                              in the image store folder of the format (fixturelib.image_dir: $CORPUS_IMAGE_STORE/
                                              <format>, default images/ of the main checkout), a VHDX container with the manifest's
                                              size and SHA-256 (of the container file); the views, dumps and tally it names are
                                              beside it, with the manifest's size and SHA-256 too; each may be there as <file>.zst
  release-split                               a fixture's own files (its images, views, dumps and tally) published in more than one
                                              release (`published.path` starts with the release tag)
  missing-devices                             the manifest's `missing_devices` are the build log's, and no file of one is listed or stored
  image-unlisted                              an image in the store the manifest does not list (a raw <slug>-img0.dd left beside
                                              its VHDX among them)
  image-in-repo                               a <slug>-img* file beside the sidecars; images never live in the repository
  view-unlisted, dump-unlisted  the manifest against the files of the folder
  view-json, view-schema, view-first, view-sort   each view line against the view line schema, volume or disk line first, sorted by the bytes of
                                              the path (range lines by offset)
  content-ranges                              a view line's `content.ranges` leave a byte out, overlap, or do not end at the size
  content-prefix                              a `content_prefix` on a line with `content` or without a refused seek or read, or longer than the size
  key-unregistered, key-number, rules-missing a scoped key (scope:name) not in the registry; a number (or numeric string, or a list of
                                              them) in a key of kind `named`
  key-kind                                    a key of kind `number` holding a value that is not a number (or a list of them), of kind
                                              `object` holding anything but a list or an object, or a kind not in named, number, text, object
                                              (`null` is fine for every kind; `text` is not checked)
  registry-row                                a registry row with more or fewer cells than the header (a `|` inside a cell)
  variant-config                              a case's `variant` that disagrees with the configuration the build log shows
                                              (fixturelib.log_configuration): a setting variant (`<tool>:<option>`, `mount`) that is not
                                              its value of it, a prose value that is only a size (`1024`) it does not hold
  placeholder-unknown, machine-path           a `$NAME` that is not one of the placeholders (fixture.md "Placeholders"), or a path of the
                                              machine that built it (/mnt/, /root/, /home/, /opt/, /run/, /tmp/, /usr/, C:\\, N:/), in a
                                              log entry, the build record, the manifest, the keys file or the readme. The tally and the
                                              views quote the image (a superblock's last mount point), so they are not checked
  manifest-dependency                         a view's `driver` or a dump's `tool` that names no entry of the manifest's `dependencies`
  rules-changed                               the tally's `cases` are not what the current case rules give for its stored facts
                                              (tally.py rematch)
  registry-source                             the registry has no Source column, or a used key's source is not `reader` or `dump`
  key-left-out                                a key on some entry lines of a view and left out of others (a key that does not apply
                                              is null; one never captured is on no line); `name_raw` and `target_raw` are only on
                                              the lines whose name or target is not valid UTF-8, and the view of a replayed log leaves
                                              out the times that the replay stamped
  fill-left                                   a `<fill` placeholder left in a file
  start-unstopped, stop-unstarted             a background process (`start`) never stopped, started again before its stop, or a
                                              `stop` with no `start` of that name before it
  case-file, case-view, case-at, case-fields, case-contains   each case entry of the tally (fixturelib.case_problems): its file is
                                              one of the manifest's images; for the `image` file its `at` is a line of the
                                              view (`volume`: the view's first line is the volume record), or a path the view
                                              cannot list that the tally's facts name and no view line shows (or, after a
                                              replay, shows under another name); the proof's fields are
                                              keys of that line or facts at `at`; the proof's `contains` lines are text of the dump
  expect-missing                              no `expect` in a manifest, though another of the folder has one (expect.py writes it)
  expect-open, expect-case, expect-result, expect-path, expect-not-compared, expect-right, expect-basis, expect-lenient, expect-also
                                              the `expect` block (fixture.md section 3.1) against the view and the build log: `open` says what
                                              the view shows; an entry for each case of `cases_introduced` and no other; its result
                                              and paths are those of the view (expect.problems). Its words and types are the schema's
  expect-stale                                an answer that was read from another disk than the image now is: a time from before its
                                              build (expect.old_times), or another image in the catalog's answers-of.tsv
  closed-job                                    a closed build's job_text against its job_sha256
  build-case-not-in-tally                     every case the build log introduces (`cases_introduced`) has an entry in the tally's cases
                                              (with `cases_added`, without `cases_dropped`: fixturelib.aimed_cases)
  build-dropped                               a case of `cases_dropped` that the build log does not aim at, or that `cases_added` names too

Output: one line (fixtures, problems; that schema checks were skipped). The problems, one per line as `slug [code] message`, go to --report FILE, or to stdout with
--verbose. Exit 0 when clean, 1 when problems were found, 2 when it could not run (no fixture found, unreadable schema).
Python 3.9+, standard library only (schema checks with jsonschema when it is installed).
"""
import argparse
import hashlib
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import casebook  # noqa: E402
import content  # noqa: E402
import expect  # noqa: E402
import fixturelib as fl  # noqa: E402
import tally as tl  # noqa: E402

OPTIONAL_VIEW_KEYS = {"name_raw", "target_raw", "entry_type", "content_prefix"}   # only on the lines of names and targets that are not valid UTF-8, of an entry whose type is not its inode's, and of a file that was refused
REPLAY_STAMPS = {"mtime", "atime", "ctime", "btime"}   # left out of a line when the replay of the log itself set them

def count_in_file(path, needle):
    """How often `needle` occurs in the file, read in pieces (a sidecar may be gigabytes)."""
    count, tail = 0, b""
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(fl.IO_CHUNK), b""):
            buf = tail + chunk
            count += buf.count(needle)
            tail = buf[-(len(needle) - 1):]   # a needle split across two pieces is counted in the next one
    return count


class Lint:
    def __init__(self, schemas, root, rules_override):
        self.s = schemas
        self.root = Path(root)
        self.rules_override = rules_override
        self.problems = []  # (slug, code, message)
        self.notes = []
        self._registries = {}
        self._names = {}
        self._expects = {}   # folder -> whether a manifest in it has an `expect` block
        self._rows = {}  # rules.md path -> [(key, cells, wanted)] of the registry rows with the wrong number of cells
        self._rows_reported = set()

    def add(self, slug, code, msg):
        self.problems.append((slug, code, msg))

    def registry(self, fmt):
        """(registry or None, why not, {key: source} or None when the table has no Source column)"""
        path = Path(self.rules_override) if self.rules_override else self.root / "catalog" / fmt / "rules.md"
        if path not in self._registries:
            if not path.is_file():
                self._registries[path] = (None, f"{path} not found", None)
            else:
                text = fl.read_text_chunked(path)
                self._rows[path] = fl.registry_row_problems(text)
                reg = fl.parse_registry(text)
                self._registries[path] = (reg, None, fl.parse_registry_sources(text)) if reg is not None else \
                    (None, f'{path} has no "Scoped view keys" section', None)
        return self._registries[path]

    def file_names(self, folder):
        """the folder's file names, sorted; read once per run. scandir knows a file from a folder without a stat of its own, which
        costs most of the run for one fixture among thousands of files on a drive mounted in WSL"""
        if folder not in self._names:
            with os.scandir(folder) as it:
                self._names[folder] = sorted(e.name for e in it if e.is_file())
        return self._names[folder]

    # ---- one fixture -----------------------------------------------------------------------------------------------------
    def fixture(self, folder, slug, others):
        fmt = folder.name
        add = lambda code, msg: self.add(slug, code, msg)  # noqa: E731
        for p in fl.slug_problems(slug, fmt):
            add("slug-rule", p)
        names = self.file_names(folder)
        longer = [o for o in others if o != slug and o.startswith(slug + "-")]
        owned = [n for n in names if (n.startswith(slug + "-") or n.startswith(slug + "."))
                 and not n.endswith(".zst")   # the published form of a file (fetch.py), not a fixture file of its own
                 and not any(n.startswith(o + "-") or n.startswith(o + ".") for o in longer)]
        for n in owned:
            if fl.name_kind(slug, n) is None:
                add("unknown-file", f"{n} is not one of the known file names of a fixture")
        kinds = {n: fl.name_kind(slug, n) for n in owned}
        for n in owned:
            if kinds[n] == "image":
                add("image-in-repo", f"{n} is beside the sidecars; images live in the image store ({fl.image_dir(fmt)})")
        store = fl.image_dir(fmt)
        stored = [p.name for p in fl.kept_files(store, slug + "-img*")]
        stored = [n for n in stored if fl.name_kind(slug, n) == "image" and not any(n.startswith(o + "-") for o in longer)]

        manifest = self.load(folder / (slug + ".manifest.json"), "manifest", slug, owned)
        build = self.load(folder / (slug + ".build.json"), "build", slug, owned)
        tally = self.load(folder / (slug + ".tally.json"), "tally", slug, owned)
        keys_file = folder / (slug + ".keys.json")
        keys = self.load(keys_file, "keys", slug, owned) if keys_file.is_file() else None
        for kind, obj in (("manifest", manifest), ("build", build), ("tally", tally), ("keys", keys)):
            if obj is None:
                continue
            for e in self.schema(kind, obj, folder / f"{slug}.{kind}.json"):
                add(kind + "-schema", e)
            if isinstance(obj, dict):
                if obj.get("fixture") != slug:
                    add("fixture-mismatch", f"{kind} says fixture {obj.get('fixture')!r}, the file name says {slug!r}")
                if obj.get("catalog") != fmt:
                    add("catalog-mismatch", f"{kind} says catalog {obj.get('catalog')!r}, the folder is {fmt!r}")
        aimed = fl.aimed_cases(build) if isinstance(build, dict) else []
        for p in fl.dropped_problems(build) if isinstance(build, dict) else ():
            add("build-dropped", p)
        broken = [c for c in aimed if casebook.class_of(c) not in (None, "VAL")]
        if broken and (len(aimed) > 1 or slug != broken[0].lower()):
            add("slug-case", f"a broken image has one case, whose name in lower case is the slug: the log aims at {', '.join(aimed)}")
        closed = build.get("closed") if isinstance(build, dict) else None
        if isinstance(closed, dict) and hashlib.sha256(str(closed.get("job_text")).encode()).hexdigest() != closed.get("job_sha256"):
            add("closed-job", "the record's job_text does not have its job_sha256")
        mdict = manifest if isinstance(manifest, dict) else {}
        bdict = build if isinstance(build, dict) else {}
        tdict = tally if isinstance(tally, dict) else {}

        def entries(key):
            v = mdict.get(key)
            return [e for e in v if isinstance(e, dict)] if isinstance(v, list) else []

        images = [e for e in entries("images") if isinstance(e.get("file"), str)]
        view_entries = [e for e in entries("views") if isinstance(e.get("file"), str)]
        dump_entries = [e for e in entries("dumps") if isinstance(e.get("file"), str)]
        image_names = [e["file"] for e in images]
        view_names = [e["file"] for e in view_entries]
        dump_names = [e["file"] for e in dump_entries]

        # the manifest against the image store and the folder: verify-manifest.py's checks, then what it does not look at
        if manifest is not None:
            for code, msg in fl.verify_manifest(folder / (slug + ".manifest.json"), store):
                add(code, msg)
            for code, msg in fl.shared_image_problems(folder, slug, images):
                add(code, msg)
            self.expect(folder, slug, mdict, bdict)
            owner = next((fl.image_owner(e["file"]) for e in images if e.get("role") == "image"), slug)
            made = bdict
            if owner not in (None, slug) and (folder / f"{owner}.build.json").is_file():
                made = json.loads((folder / f"{owner}.build.json").read_text(encoding="utf-8"))
            image = next((store / e["file"] for e in images if e.get("role") == "image"), None)
            if mdict.get("sector_size", 512) != fl.sector_size(made, image):
                add("sector-size", f"the manifest's sector_size {mdict.get('sector_size', 512)} is not the build log's or stored image's {fl.sector_size(made, image)}")
            said = [e.get("device") for e in entries("missing_devices")]
            if said != list(fl.missing_devices(made)):
                add("missing-devices", f"the manifest's missing_devices {said} are not the build log's {list(fl.missing_devices(made))}")
            for n in said:
                if f"{owner}-img{n}.{fl.CONTAINER}" in image_names + stored:
                    add("missing-devices", f"{owner}-img{n}.{fl.CONTAINER} is a missing device, and it is listed or stored")
        own = [e for e in images if fl.image_owner(e["file"]) == slug] + view_entries + dump_entries \
            + [e for e in entries("tally") if isinstance(e.get("file"), str)]
        tags = sorted({e["published"]["path"].split("/")[0] for e in own
                       if isinstance(e.get("published"), dict) and isinstance(e["published"].get("path"), str)})
        if len(tags) > 1:
            add("release-split", f"the fixture's own files are published in {len(tags)} releases ({', '.join(tags)}); one release holds them all")
        named_keys = sorted({e["keys"] for e in view_entries if isinstance(e.get("keys"), str)})
        for k in named_keys:
            if k != keys_file.name:
                add("keys-name", f"a view names keys file {k}; a fixture's keys file is {keys_file.name}")
            elif keys is None:
                add("keys-missing", f"a view names {k}, which is not beside the manifest")
        if keys is not None and manifest is not None and keys_file.name not in named_keys:
            add("keys-unlisted", f"{keys_file.name} is in the folder and no view of the manifest names it")
        for n in stored:
            if manifest is not None and n not in image_names:
                add("image-unlisted", f"{n} is in the image store and not in the manifest")
        for n in owned:
            if kinds.get(n) == "view" and manifest is not None and n not in view_names:
                add("view-unlisted", f"{n} is in the folder and not in the manifest")
            if kinds.get(n) == "dump" and manifest is not None and n not in dump_names:
                add("dump-unlisted", f"{n} is in the folder and not in the manifest")

        # the paths the tally's cases name: their view lines are kept whole for the case checks, of the rest only path and object
        cases = tdict.get("cases") if isinstance(tdict.get("cases"), dict) else {}
        keep = {c.get("at") for c in cases.values() if isinstance(c, dict)}
        name = slug + ".view.jsonl"
        after_replay = any(fl.replayed(fmt, e.get("mount")) for e in view_entries)
        lines = self.view(folder, slug, fmt, name, keep, after_replay) if (folder / name).is_file() else None
        for n in dump_names:
            if (folder / n).is_file():
                with open(folder / n, encoding="utf-8", errors="replace") as f:
                    first = f.readline().rstrip("\r\n")
                if first != f"# fixture: {slug}":
                    add("fixture-mismatch", f"{n}: the first line is {first[:60]!r}, not '# fixture: {slug}'")

        self.fills(folder, slug, owned, kinds)
        self.log(slug, bdict)
        self.paths(folder, slug, {"build": build, "manifest": manifest, "keys": keys})
        names = {d.get("name") for d in mdict.get("dependencies") or [] if isinstance(d, dict)}
        for e, key in [(e, "driver") for e in view_entries] + [(e, "tool") for e in dump_entries]:
            if e.get(key) not in names:
                add("manifest-dependency", f"{e['file']}: {key} {e.get(key)!r} names no entry of the manifest's dependencies")
        tcases = tdict.get("cases") if isinstance(tdict.get("cases"), dict) else None
        if tcases is not None:
            self.cases(folder, slug, images, dump_names, lines, tdict, after_replay)
            self.rematch(folder, slug, tdict)
            owner = next((fl.image_owner(e["file"]) for e in images if e.get("role") == "image"), slug)
            made = bdict
            if owner not in (None, slug) and (folder / f"{owner}.build.json").is_file():
                made = fl.load_json(folder / f"{owner}.build.json")   # a shared image: its owner's log made it
            cfg = fl.log_configuration(made)
            if cfg["format_argv"]:
                for cid, c in sorted(tcases.items()):
                    variant = c.get("variant") if isinstance(c, dict) else None
                    if isinstance(variant, dict):
                        for p in fl.variant_problems(variant, cfg):
                            add("variant-config", f"{cid}: {p}")
            for c in sorted(set(fl.aimed_cases(bdict)) - set(tcases)):
                add("build-case-not-in-tally", f"{c} is introduced by the build log and not in the tally's cases")

    def expect(self, folder, slug, manifest, build):
        """The manifest's `expect` block against the view and the build log."""
        block = manifest.get("expect")
        if block is None:
            if folder not in self._expects:
                self._expects[folder] = any(count_in_file(folder / n, b'\n  "expect": {') for n in self.file_names(folder) if n.endswith(".manifest.json"))
            if self._expects[folder]:
                self.add(slug, "expect-missing", "the manifest has no `expect` block, and others of the folder have one")
            return
        try:
            view = expect.load_view(manifest, [folder])
            found = expect.problems(block, fl.aimed_cases(build), view) if view else []   # an absent view has its own problem
            seen = folder / f"{slug}.view.jsonl"
            found += [("expect-stale", f"{c}: {p}: {k} {v} is from before this disk was built, and not in the view")
                      for c, p, k, v in expect.old_times(block, build) if not (seen.is_file() and count_in_file(seen, v[:19].encode()))]
            if other := expect.other_image(self.root / "catalog" / folder.name, slug, manifest, block):
                found.append(("expect-stale", other))
        except (KeyError, IndexError, TypeError, ValueError, AttributeError):
            return   # not of the schema's shape, which manifest-schema says
        for code, msg in found:
            self.add(slug, code, msg)

    def schema(self, kind, obj, path):
        """The schema problems of a JSON sidecar: its `$schema` is the relative path to the schema of its kind, and it validates
        against it."""
        problem = fl.schema_ref_problem(obj.get("$schema") if isinstance(obj, dict) else None, kind, path)
        if problem:
            return [problem]
        return self.s.errors(obj, fl.schema_id(kind))

    def load(self, path, what, slug, owned):
        if not path.is_file():
            self.add(slug, what + "-missing", f"{path.name} is missing")
            return None
        try:
            return json.loads(fl.read_text_chunked(path))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as e:
            self.add(slug, what + "-json", f"{path.name}: {e}")
            return None

    # ---- views -----------------------------------------------------------------------------------------------------------
    def view(self, folder, slug, fmt, name, keep=(), replayed=False):
        """Check one view file, read line by line (a view of millions of entries is gigabytes). Returns what the case checks
        need, not every line: the first line, the entry lines whose path is in `keep` (the tally's case paths) whole, and of
        every other entry line its path and object number only (None for a bad line). replayed: the driver replayed the volume's log."""
        add = lambda code, msg: self.add(slug, code, msg)  # noqa: E731
        out = []
        reg, why, sources, reg_loaded = None, None, None, False
        scoped_seen = {}  # key -> [first line, count]
        bad_kind = {}  # key -> [first bad line, its value, count] for named, number and object keys
        key_sets = {}  # frozenset of an entry line's keys -> [first line, count]
        prev_path, prev_off, boots = None, None, 0
        idx = -1
        try:
            f = open(folder / name, "rb")
        except OSError as e:
            add("view-json", f"{name}: {e}")
            return []
        with f:
            # LF only: a JSON string may hold U+2028 (fl.view_paths_and_lines); a trailing CR is dropped
            for n, rawb in enumerate(f, 1):
                try:
                    raw = rawb.decode("utf-8").rstrip("\n").rstrip("\r")
                except UnicodeDecodeError as e:
                    add("view-json", f"{name}:{n}: {e}")
                    idx += 1
                    out.append(None)
                    continue
                idx += 1
                if not raw.strip():
                    add("view-json", f"{name}:{n}: blank line")
                    out.append(None)
                    continue
                try:
                    obj = json.loads(raw)
                except json.JSONDecodeError as e:
                    add("view-json", f"{name}:{n}: {e}")
                    out.append(None)
                    continue
                errs = self.s.errors(obj, fl.schema_id("view"))
                for e in errs[:3]:
                    add("view-schema", f"{name}:{n}: {e}")
                if not isinstance(obj, dict):
                    out.append(obj)
                    continue
                head = "volume" in obj or "disk" in obj
                bytes_of = obj.get("content")
                bad = content.range_problem(bytes_of["ranges"], obj.get("size")) if isinstance(bytes_of, dict) and "ranges" in bytes_of else None
                if bad:
                    add("content-ranges", f"{name}:{n}: {bad}")
                part = obj.get("content_prefix")
                if isinstance(part, dict):
                    if bytes_of is not None or not {"seek", "read"} & set(obj.get("errors") or {}):
                        add("content-prefix", f"{name}:{n}: `content_prefix` is only for a file without `content` whose seek or read is in `errors`")
                    elif isinstance(part.get("bytes"), int) and isinstance(obj.get("size"), int) and part["bytes"] > obj["size"]:
                        add("content-prefix", f"{name}:{n}: {part['bytes']} bytes were read of a file of {obj['size']}")
                if idx == 0 and not head:
                    add("view-first", f"{name}:{n}: the first line must be the volume or disk record")
                if idx == 0 and head and obj.get("fixture") != slug:
                    add("fixture-mismatch", f"{name}:{n}: the first line says fixture {obj.get('fixture')!r}, the file name says {slug!r}")
                if idx > 0 and head:
                    add("view-first", f"{name}:{n}: a volume or disk record after the first line")
                if "boot" in obj:
                    if obj["boot"] != boots or prev_path is not None:
                        add("view-sort", f"{name}:{n}: boot entry {obj['boot']!r}: boot lines follow the first line, numbered from 0")
                    boots += 1
                if isinstance(obj.get("path"), str):
                    ks = key_sets.setdefault(frozenset(set(obj) - OPTIONAL_VIEW_KEYS), [n, 0])
                    ks[1] += 1
                    b = obj["path"].encode("utf-8", "surrogatepass")
                    if prev_path is not None and b < prev_path[0]:
                        add("view-sort", f"{name}:{n}: path {obj['path']!r} sorts before {prev_path[1]!r} (bytes of the path)")
                    prev_path = (b, obj["path"])
                if isinstance(obj.get("range"), list) and obj["range"] and isinstance(obj["range"][0], int):
                    if prev_off is not None and obj["range"][0] < prev_off:
                        add("view-sort", f"{name}:{n}: range offset {obj['range'][0]} is before {prev_off}")
                    prev_off = obj["range"][0]
                holder = obj.get("volume") if "volume" in obj else obj.get("disk") if "disk" in obj else obj
                if isinstance(holder, dict):
                    for k, v in holder.items():
                        if ":" not in k:
                            continue
                        scoped_seen.setdefault(k, [n, 0])[1] += 1
                        if not reg_loaded:
                            reg, why, sources = self.registry(fmt)
                            reg_loaded = True
                        kind = reg.get(k) if reg else None
                        bad = (kind == "named" and fl.find_numbers(v)) \
                            or (kind == "number" and v is not None and not fl.is_number_value(v)) \
                            or (kind == "object" and v is not None and not isinstance(v, (list, dict)))
                        if bad:
                            bk = bad_kind.setdefault(k, [n, v, 0])
                            bk[2] += 1
                if idx == 0 or head or not isinstance(obj.get("path"), str) or obj["path"] in keep:
                    out.append(obj)
                else:
                    out.append({"path": obj["path"], "object": obj.get("object")})
        total = sum(c for _, c in key_sets.values())
        every = set().union(*key_sets) if key_sets else set()
        for k in sorted(every):
            lacking = [(first, c) for ks, (first, c) in key_sets.items() if k not in ks]
            if lacking and not (replayed and k in REPLAY_STAMPS):
                count = sum(c for _, c in lacking)
                add("key-left-out", f"{name}:{min(first for first, _ in lacking)}: key {k!r} is left out of {count} entry line(s) "
                                    f"and on {total - count}; a key that does not apply to an entry is null")
        if scoped_seen:
            if reg is None:
                add("rules-missing", f"{name}: scoped keys present and no registry: {why}")
            else:
                path = Path(self.rules_override) if self.rules_override else self.root / "catalog" / fmt / "rules.md"
                if (slug, path) not in self._rows_reported:
                    self._rows_reported.add((slug, path))
                    for key, cells, wanted in self._rows.get(path, []):
                        add("registry-row", f"{path.name}: registry row {key!r} has {cells} cells, the header has {wanted} "
                                            "(a `|` inside a cell splits the row; write it as \\| or leave it out)")
                if sources is None:
                    add("registry-source", f"{name}: the registry has no Source column (reader or dump, rules-template section 8)")
                for k, (n, count) in sorted(scoped_seen.items()):
                    if k in reg and sources is not None and sources.get(k) not in fl.REGISTRY_SOURCES:
                        add("registry-source", f"{name}:{n}: the registry gives key {k!r} source {sources.get(k)!r}, not reader or dump")
                    if k not in reg:
                        add("key-unregistered", f"{name}:{n}: scoped key {k!r} is not in the registry ({count} line(s))")
                    elif k in bad_kind:
                        ln, v, c = bad_kind[k]
                        if reg[k] == "named":
                            add("key-number", f"{name}:{ln}: key {k!r} is `named` and holds {json.dumps(fl.find_numbers(v)[0])} "
                                              f"({c} line(s))")
                        elif reg[k] == "number":
                            add("key-kind", f"{name}:{ln}: key {k!r} is `number` and holds {json.dumps(v)[:40]} "
                                            f"({c} line(s)); a number or a list of numbers")
                        else:
                            add("key-kind", f"{name}:{ln}: key {k!r} is `object` and holds {json.dumps(v)[:40]} "
                                            f"({c} line(s)); a list or an object")
                    elif reg[k] not in ("named", "number", "object", "text"):
                        add("key-kind", f"{name}:{n}: the registry gives key {k!r} kind {reg[k]!r}, not one of "
                                        f"{', '.join(fl.REGISTRY_KINDS)}")
        return out

    # ---- leftovers, hashes, claims ---------------------------------------------------------------------------------------
    def fills(self, folder, slug, owned, kinds):
        for n in owned:
            if kinds.get(n) in (None, "image"):
                continue
            try:
                c = count_in_file(folder / n, b"<fill")
            except OSError:
                continue
            if c:
                self.add(slug, "fill-left", f"{n}: {c} `<fill` placeholder(s) left")

    def log(self, slug, build):
        add = lambda code, msg: self.add(slug, code, msg)  # noqa: E731
        log = build.get("log") if isinstance(build.get("log"), list) else []
        log = [e for e in log if isinstance(e, dict)]
        ordered = [e for _, e in sorted(enumerate(log), key=lambda ie: (fl.parse_time(ie[1].get("timestamp")) or 0.0, ie[0]))]
        running = {}  # name -> the start entry not yet stopped
        for e in ordered:
            if e.get("kind") == "start":
                if e.get("name") in running:
                    add("start-unstopped", f"{e.get('name')!r} started at {e.get('timestamp')} while the start at "
                                           f"{running[e.get('name')].get('timestamp')} was not stopped")
                running[e.get("name")] = e
            elif e.get("kind") == "stop":
                if running.pop(e.get("name"), None) is None:
                    add("stop-unstarted", f"stop of {e.get('name')!r} at {e.get('timestamp')} with no start before it")
        for nm, e in sorted(running.items(), key=lambda kv: str(kv[0])):
            add("start-unstopped", f"{nm!r} started at {e.get('timestamp')} and never stopped")

    def paths(self, folder, slug, sidecars):
        """Placeholders and machine paths in the build record (its log entries by timestamp), the manifest, the keys file and the
        readme: one problem per code and place."""
        seen = set()
        # The values of the manifest's `expect` are what the image holds (a junction target C:\target) and tally rules copied
        # from tally-rules.tsv (the NTFS name $Bad): no paths of this machine and no placeholders. The readme quotes some of them.
        quoted = [s for s in fl.strings((sidecars.get("manifest") or {}).get("expect")) if fl.path_problems(s)]
        for kind, obj in sidecars.items():
            if not isinstance(obj, dict):
                continue
            parts = [(f"log entry at {e.get('timestamp')}", e) for e in obj.get("log") or [] if isinstance(e, dict)] \
                if kind == "build" else []
            rest = {k: v for k, v in obj.items() if k != "log"}
            if kind == "build" and isinstance(rest.get("closed"), dict):   # job_text: a committed file, word for word
                rest["closed"] = {k: v for k, v in rest["closed"].items() if k != "job_text"}
            if kind == "manifest":
                rest.pop("expect", None)
                rest["images"] = [{k: v for k, v in e.items() if k != "full_path"} for e in rest.get("images") or [] if isinstance(e, dict)]   # a placeholder in the image
            parts.append((f"{slug}.{kind}.json", rest))
            for where, part in parts:
                for s in fl.strings(part):
                    for code, msg in fl.path_problems(s):
                        if (code, where) not in seen:
                            seen.add((code, where))
                            self.add(slug, code, f"{where}: {msg}")
        rp = folder / f"{slug}.readme.md"
        if rp.is_file():
            text = rp.read_text(encoding="utf-8", errors="replace")
            for r in sorted(quoted, key=len, reverse=True):
                text = text.replace(r.rstrip("."), "")
            for code, msg in fl.path_problems(text):
                self.add(slug, code, f"{rp.name}: {msg}")

    def rematch(self, folder, slug, tally):
        """The tally's cases against what the current tally rules (<root>/catalog/<format>/tally-rules.tsv) give for its stored
        facts. Skipped for a folder outside <root>/images/ or a catalog without rules."""
        fmt = folder.name
        tl.REPO = self.root.resolve()
        if not tl.rules_path(fmt).is_file() or tl.REPO / "images" / fmt != folder.resolve():
            return
        try:
            want = tl.recomputed_cases(fmt, slug, tally)
        except (tl.Fatal, ValueError, KeyError, TypeError) as e:
            self.add(slug, "rules-changed", f"the cases cannot be recomputed from the stored facts: {e}")
            return
        got = tally.get("cases") or {}
        differ = sorted(c for c in set(want) | set(got) if want.get(c) != got.get(c))
        if differ:
            self.add(slug, "rules-changed", f"{len(differ)} case entr(ies) differ from what the current rules give for the stored "
                                            f"facts ({', '.join(differ[:5])}{', ...' if len(differ) > 5 else ''}): run tally.py "
                                            f"rematch {slug}")

    def cases(self, folder, slug, images, dump_names, lines, tally, after_replay):
        image_names = [e["file"] for e in images]
        image_file = next((e["file"] for e in images if e.get("role") == "image"), None)
        dump_text = None
        if dump_names and (folder / dump_names[0]).is_file():
            dump_text = (folder / dump_names[0]).read_bytes().decode("utf-8", "replace")
        facts = {e.get("file"): (e.get("volume") or {}, e.get("objects") or {}) for e in tally.get("images") or []
                 if isinstance(e, dict)}
        lines = lines and [o for o in lines if isinstance(o, dict)]
        view_path = tl.view_path_of(slug.split("-")[0])
        for cid, entry in sorted(tally["cases"].items()):
            vf, of = facts.get(entry.get("file", image_file) if isinstance(entry, dict) else None, ({}, {}))
            for code, msg in fl.case_problems(cid, entry, image_names, image_file, lines, vf, of, dump_text, view_path, after_replay):
                self.add(slug, code, f"{cid}: {msg}")


def discover(target):
    """[(folder, slug)] for a target: a folder (all its fixtures) or a manifest/build record."""
    t = Path(target)
    if t.is_dir():
        slugs = set()
        with os.scandir(t) as it:
            for e in it:
                for suf in (".manifest.json", ".build.json"):
                    if e.name.endswith(suf) and e.is_file():
                        slugs.add(e.name[:-len(suf)])
        return t, sorted(slugs)
    for suf in (".manifest.json", ".build.json"):
        if t.name.endswith(suf):
            if not t.parent.is_dir():
                raise fl.Fatal(f"not found: {t}")
            return t.parent, [t.name[:-len(suf)]]
    raise fl.Fatal(f"not a fixture folder or a .manifest.json/.build.json: {target}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("targets", nargs="+")
    ap.add_argument("--rules", help="the catalog's rules.md (default: <root>/catalog/<format>/rules.md)")
    ap.add_argument("--root", default=".", help="the repository root (default: the current directory)")
    ap.add_argument("--schemas", help="the folder of the sidecar schemas (default: %s)" % fl.SCHEMA_DIR)
    ap.add_argument("--report", help="write the problems to this file")
    ap.add_argument("--verbose", action="store_true", help="print the problems (and notes) instead of only the count")
    a = ap.parse_args()
    try:
        schemas = fl.Schemas(a.schemas)
        if schemas.available:
            schemas.validator(fl.schema_id("manifest"))  # an unreadable schemas folder is exit 2
        fl.CATALOG_ROOT = Path(a.root).resolve() / "catalog"
        lint = Lint(schemas, a.root, a.rules)
        count = 0
        for target in a.targets:
            folder, slugs = discover(target)
            if not slugs:
                raise fl.Fatal(f"no fixture (no .manifest.json or .build.json) in {folder}")
            every = [s for s in discover(folder)[1]]
            for slug in slugs:
                lint.fixture(folder, slug, every)
                count += 1
    except fl.Fatal as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    except OSError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    lines = [f"{s} [{c}] {m}" for s, c, m in lint.problems]
    if a.report:
        Path(a.report).write_text("".join(l + "\n" for l in lines), encoding="utf-8", newline="\n")
    if a.verbose:
        for l in lines:
            print(l)
        for n in lint.notes:
            print("note: " + n)
    codes = sorted({c for _, c, _ in lint.problems})
    print(f"lint-fixture: {count} fixture(s), {len(lint.problems)} problem(s)" + (f" [{', '.join(codes)}]" if codes else "")
          + (f"; see {a.report}" if a.report and lines else "")
          + ("" if schemas.available else "; schema checks skipped (jsonschema is not installed)"))
    return 1 if lint.problems else 0


if __name__ == "__main__":
    sys.exit(main())
