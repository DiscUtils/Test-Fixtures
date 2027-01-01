"""Folder mode of job.exe on this PC: runs the steps that need no volume in a new empty folder and compares the result
with the model twice: by reading the files with Python, and by the listing that job.exe wrote.

  test-folder.py JOB.EXE EMPTY_FOLDER
"""
import os, subprocess, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "host"))
import jobmodel

exe, top = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2])
if os.path.exists(top): sys.exit("the folder must not exist: " + top)
root, logs = os.path.join(top, "root"), os.path.join(top, "log")
os.makedirs(root); os.makedirs(logs)
jobs = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "jobs")
# the real job of Windows 2000 without the steps that need a volume or the right to give files away
skip = ("tool", "query", "close", "owner", "acl", "junction", "objid")
lines = [l for l in open(os.path.join(jobs, "w2k-forms.job"), encoding="utf-8").read().split("\n")]
lines = [l for l in lines if not l.replace("limit=300 ", "").startswith(skip) and not l.startswith("#")]
extra = ['mkdir more', 'file more/a.bin rand 77 200001', 'append more/a.bin text 100', 'size more/a.bin 150000', 'rename more/a.bin more/b.bin',
         'file more/gone.txt str x', 'delete more/gone.txt', 'acl more/b.bin +S-1-1-0:0x1F01FF:0', 'may file more/b.bin str "exists already"',
         'file more/fill.bin fill e5 70000']
at = next(i for i, l in enumerate(lines) if l.startswith("list "))
lines[at:at] = extra
job = os.path.join(top, "JOB.TXT")
open(job, "w", encoding="utf-8", newline="\n").write("\n".join(lines))
r = subprocess.run([exe, "/folder", root, job, logs], creationflags=subprocess.CREATE_NO_WINDOW, timeout=300)
log = open(os.path.join(logs, "LOG.TXT"), encoding="latin-1", newline="").read()
print("job.exe exit code", r.returncode)
if r.returncode:
    print(log[-1500:]); sys.exit(1)
model = jobmodel.load(job, log)
print("steps not done:", [s[1] for s in model.skipped])
bad = jobmodel.compare_listing(model, open(os.path.join(logs, "LIST.TXT"), encoding="latin-1", newline="").read())
print("listing against the job:", bad[:20] or "agrees", len(bad))
wrong = 0
for path, node in model.files.items():
    if node.folder: continue
    for s, data in node.streams.items():
        if open("\\\\?\\" + os.path.join(root, *path.split("/")) + (":" + s if s else ""), "rb").read() != data:
            print("content differs:", path, s); wrong += 1
print("content read by Python: %d files, %d wrong" % (sum(not n.folder for n in model.files.values()), wrong))
sys.exit(bool(bad or wrong))
