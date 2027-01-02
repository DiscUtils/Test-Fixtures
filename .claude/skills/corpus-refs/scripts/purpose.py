#!/usr/bin/env python3
"""purpose.py SLUG...: puts the design's purpose into the readme's open place, or renews it (the last paragraph is the purpose)."""
import json, re, sys
from pathlib import Path
REPO = Path(__file__).resolve().parents[4]
for slug in sys.argv[1:]:
    d = json.loads((REPO / f"catalog/refs/designs/{slug}.json").read_text(encoding="utf-8")); f = REPO / f"images/refs/{slug}.readme.md"; s = f.read_text(encoding="utf-8").rstrip()
    end = (f" It starts from {d['base_fixture']}; a reader with the mistake: " + " ".join(x[0].lower() + x[1:].rstrip(".") + "." for x in d["shows"].values())) if "base_fixture" in d else f" Written by {WRITERS[d['closed']['writer']]} in one job." if (WRITERS := {"server2025": "Windows Server 2025", "server2016": "Windows Server 2016", "server2019": "Windows Server 2019", "server2022": "Windows Server 2022", "upgraded": "an older Windows Server and then Windows Server 2025"}) else ""
    head = s[:s.index("<fill:")] if "<fill:" in s else s[:s.rindex("\n\n") + 2]
    f.write_text(head + d["purpose"] + end + "\n", encoding="utf-8", newline="\n")
