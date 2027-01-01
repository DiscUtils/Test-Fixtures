"""fsop.py read: the whole file is read, holes included. python tools/corpus/common/tests/test_read.py (Linux)."""
import subprocess
import sys
import tempfile
from pathlib import Path

FSOP = Path(__file__).resolve().parents[1] / "fsop.py"

with tempfile.TemporaryDirectory() as d:
    f = Path(d) / "f"
    with open(f, "wb") as out:
        out.write(b"x")
        out.truncate(3000000)
    said = subprocess.run([sys.executable, str(FSOP), "read", str(f)], capture_output=True, text=True, check=True).stdout
    assert said.strip() == "3000000", said
print("ok")
