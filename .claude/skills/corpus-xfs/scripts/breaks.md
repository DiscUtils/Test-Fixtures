# Break files: `catalog/xfs/breaks/<name>.json`

One file per broken case: one edit of an image. `run-break.py` runs it against the driver and `xfs_repair`; the case's image is built from
the same file, with that script's own `edit()`. So a break is written once, as an edit that has been run. The name is the case's name, or
`<old>-<n>` where `names.tsv` has `old` with the image `...-inv-...-<n>`.

The file is one `run-break.py` experiment with its base inline, plus the result to expect:

```json
{"id": "XFS-GRD-INODE-017",
 "base": {"mkfs": "-i nrext64=0 -l size=64m", "size": "300m", "steps": "echo hello >f", "end": "umount"},
 "edits": [{"ed": "I('/f').w(24, 8, 1)"}],
 "mount": "ro",
 "expected": {"reader": "error-on-access", "checker": "fix-no-loss"}}
```

The keys are those in the header of `run-break.py`. Narrower than what the script itself accepts:

- **`steps`**: `mkdir`, `touch`, `echo TEXT >f`, `:>f`, `ln`, `mv`, `rm`, `chmod`, `chown`, `truncate`, `setfattr`, `setfacl`, `mknod`,
  `fallocate`, `xfs_io`, `xfs_quota`, `sync`, `cp --reflink=always`, and `for` loops over a list or `seq`. No pipes, `$(...)`,
  `$((...))`, `while` or helper scripts.
- **A saved word of the log** that a reader shows is named by its text (`{"word": TEXT, ...}`), never by its place.
- **Edits name files by path**, never by inode or block number: the build creates a folder of its own first, and the numbers move.
- **No `sh` edits.** Structures are changed with `ed` statements (`ed.py`, header) or `db`; log items with the item edits.
- **Base** as small as the break allows, with the log size named.
- **A break that needs more than this** is written anyway, with `"needs": "what the format lacks"`.

`make-designs.py check-break FILE...` says whether a file can be built. Check a few of a new kind before writing many.
