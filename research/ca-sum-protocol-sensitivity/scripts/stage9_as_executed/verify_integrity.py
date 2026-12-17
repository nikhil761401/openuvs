"""Compare current outputs/ (excluding stage9) with the pre-execution manifest. Read-only."""
import sys
sys.dont_write_bytecode = True
from s9_common import *
pre = {}
for ln in open(ROOT / "00_protocol" / "ORIGINAL_OUTPUTS_SHA256_PRE.txt"):
    if ln.strip():
        h, rel = ln.rstrip("\n").split("  ", 1); pre[rel] = h
now = {p.relative_to(OUTPUTS).as_posix(): sha256_file(p) for p in sorted(OUTPUTS.rglob("*")) if p.is_file() and ROOT not in p.parents}
changed = [k for k in pre if k in now and pre[k] != now[k]]
removed = [k for k in pre if k not in now]
added = [k for k in now if k not in pre]
print(f"pre={len(pre)} now={len(now)} changed={len(changed)} removed={len(removed)} added={len(added)}")
for t, l in (("CHANGED", changed), ("REMOVED", removed), ("ADDED", added)):
    for k in l: print(t, k)
sys.exit(1 if (changed or removed) else 0)
