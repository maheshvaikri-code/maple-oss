# Check an independently registered audit interval

The private `maple.durable._custody` adapter runs under an archive
administrator's account. It accepts a complete interval only after verifying
the submitted bytes, copying eligible batches and reading every copy back.
It never grants permission to purge evidence, lift a hold or resume service.

## Operator setup

1. Follow [audit capture](audit.md). Keep a separate immutable register of
   source, workspace, unique cutover, inclusive sequence endpoints and ordered
   pins. Check freshness and continuity against the prior checkpoint. Select
   the window from that register. Only the bytes come from the sender.
2. Derive the source from the authenticated channel. The audit v1 header
   contains workspace and cutover. Binding the source to those pins requires
   the operator's register. A self-reported source provides no authentication.
3. Provision `window.directory` with mode 0700 under a protected physical
   absolute root using [local archive controls](audit-archive.md). Its name
   encodes the case-sensitive ASCII source in hex. Exclude application writers
   from the account, directory, register and policy service. Use only opaque
   identifiers. Restrict and encrypt copies and backups in the approved region.
4. Supply a trusted callback for the entire interval. Return current UTC
   epoch seconds, the longest applicable retention in seconds and a boolean
   covering all holds. Both numbers must be positive integers below 2^63.
   Return `None` on uncertainty. Coordinate policy changes with the custodian
   because polling cannot prevent a change during a write.

## Synthetic POSIX rehearsal

This simulates the register, authenticated source and clock in one process.
Use independent controls to establish actual separation of authority.

```python
from pathlib import Path
from tempfile import TemporaryDirectory

from maple.durable._custody import CustodyWindow, Retention
from maple.durable.audit import Event, seal

def current():
    return Retention(now=130, retention_seconds=10, held=False)

a, p = seal("lab", "c1", (Event(8, 110, "op", "grant", "role", "allowed"),))
b, q = seal("lab", "c1", (Event(9, 120, "op", "grant", "role", "denied"),))
with TemporaryDirectory() as temporary:
    root = Path(temporary).resolve()
    window = CustodyWindow(root, "obs", "lab", "c1", 8, 9, (p, q))
    window.directory.mkdir(mode=0o700)
    window.ingest((a, b), source="obs", policy=current)
    window.check(policy=current)
```

Limit input to 128 batches per registered window and 2 MiB per batch
before buffering. Allow space for both input and readback. The custodian
checks every pin and the newest observation time before copying, refreshes
policy before each publication and checks policy again after readback.
A hold or insufficient age blocks acceptance. Run `check` independently
after restore and before relying on a previous result.

On any error, preserve originals and copies and notify the archive
administrator using only the failure code. `CUSTODY_SOURCE` rejects an
invalid or unauthorized source. Other failures follow the linked audit
and archive guides. Policy provider exceptions propagate. Writes are
atomic per batch. A later conflict, interrupted copy or policy change can
leave a partial or even full set of files without acceptance. Resolve the
cause, then retry the same interval with the original pins and fresh policy.
Retries verify existing files without replacing them. Never infer success
from a listing. The administrator owns disposition and hold decisions.
