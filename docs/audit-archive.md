# Local audit custody

The custodian runs `maple.durable.archive` on a protected local POSIX
filesystem with hard links, descriptor-relative operations and file and
directory fsync. Provision a dedicated, empty directory owned by the
custodian with mode 0700. Supply its physical absolute path as a
`pathlib.Path` without symlinks or parent traversal. On macOS use
`/private/var/...` where `/var` is a link. Protect the ancestor directories,
check ACLs and mount permissions, encrypt storage and restrict the account
to trusted custody processes. The module neither provisions these controls
nor provides administrator-proof immutability.

Use [independent observation and pin custody](audit.md). Keep only opaque
identifiers in events. The operator maintains an immutable register outside
this directory with an expected workspace, cutover, sequence range and
ordered pins. Stop if that register, current hold status, trusted UTC clock
or approved policy is missing or uncertain. Preserve the original source.

## Local rehearsal

This synthetic example simulates the register in memory. In operation,
obtain the pin independently of the writer. Replace the rehearsal directory
with the provisioned directory. Use current epoch seconds, the longest
applicable retention in seconds and an explicit boolean covering every
applicable hold. Refresh these inputs at each policy check.

```python
from pathlib import Path
from tempfile import TemporaryDirectory

from maple.durable.archive import eligible, publish, read_batch
from maple.durable.audit import Event, seal, verify_batches

event = Event(8, 110, "op1", "grant", "role2", "allowed")
data, pin = seal("lab", "c1", (event,))
with TemporaryDirectory() as temporary:
    root = Path(temporary).resolve()
    publish(root, data, pin, now=140, retention_seconds=30, held=False)
    recovered = read_batch(root, pin)
    verify_batches("lab", "c1", ((recovered, pin),), first=8, last=8)
    assert eligible(root, pin, now=140, retention_seconds=30, held=False)
    assert not eligible(root, pin, now=141, retention_seconds=30, held=True)
```

- `publish` rejects invalid, held or immature batches before creating a
  file. It exclusively creates a 0600 staging file, flushes and syncs it,
  hard-links it into place without replacement, removes its own staging
  name, syncs the directory and verifies readback. A retry with the same
  bytes and pin preserves the existing file. The filename hashes the
  canonical audit header and inclusive sequence endpoints. A competing
  version of the same interval must pass the same readback check.
- `read_batch` reads at most 2 MiB plus one byte and returns verified
  bytes. It rejects links, nonregular files, wrong owners and modes other
  than 0600. Retrieve every expected pin and run `verify_batches` on each
  registered window of up to 128 batches. Only the independent interval
  check detects missing windows, gaps and overlap across distinct batches.
- `eligible` requires fresh verified readback and current policy. It returns
  false under a hold or before expiry. A positive result grants no authority
  to purge, release a hold or resume operations.

## Failure handling

On `DurableError`, stop and alert the custodian with only the error code.
Keep writers fenced and all evidence protected. `ARCHIVE_PENDING` means
another writer or an interrupted operation left a staging name. Check for
an active writer and escalate residual files for controlled inspection.
Never infer completion from a directory listing or remove a staging file
automatically after a crash. `ARCHIVE_IO` includes open and sync failures.
A final file can exist after failed directory sync. After resolving the
cause, recheck policy and retry the original bytes with the original pin.
`UNSAFE_ARCHIVE` indicates an unsafe location or file, `ARCHIVE_MISSING` a
missing batch and `ARCHIVE_INELIGIBLE` a blocked copy. Treat audit validation
errors as described in [the verification guide](audit.md).

The checks cover cooperating writers and the observed bytes at read time.
They cannot prevent a privileged user or another process with custody
credentials from changing storage. Monitor independently and rehearse
recovery from protected backups. Test power-loss behavior on the target
filesystem and hardware before relying on its durability guarantees.
