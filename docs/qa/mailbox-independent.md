# Independent verification of mailbox 0.1

**QA Engineer · 2026-12-23 · Local protocol checks passed after correction**

I tested the [brief](../briefs/mailbox.md) against the working tree over
`30c24db`, including the nested private-field correction. Python 3.12.16
ran the protocol and Core tests. The digest covers the code, portable
fixtures and test inputs.

```text
$ cat maple/core/mailbox/*.py maple/core/mailbox/spec/*.json tests/mailbox/*.py | shasum -a 256
507fb74905957f8a46480e9641e3a42798c55bb804d4b44161f78ead861c26e1  -
```

## Acceptance and edge cases

| Criterion | Independent check | Outcome |
| --- | --- | --- |
| M1 | Display parsing, malformed separators, URL encoding, name, label and domain limits | Passed, including JavaScript encodeURIComponent |
| M2 | JSON failures, Unicode references, packet and envelope sizes | Passed |
| M3 | Six kinds, opt-in acceptance, unauthorized routing, retry conflicts, result ownership, completion followed by late receipt | Passed |
| M4 | Adapter snapshot restart, swapped sender, duplicate receipt, changed payload, sizes, private data | Passed after correction. See [revision 3 exchange](mailbox-legacy.md) for application evidence. |
| M5 | Portable cases, standalone guide snippets, Core tests | Passed within scope. Wheel, unchanged revision 3 suite and full regression run are separate checks. |

For each row below I tried the limit minus one, the limit and the limit
plus one. The first three lengths count ASCII characters. The rest count
UTF-8 bytes. I varied a Unicode reference descriptor, a local packet
field, and trailing JSON spaces on each bounded inbound wire.

```text
name 48 OK OK INVALID_ADDRESS
label 63 OK OK INVALID_ADDRESS
domain 253 OK OK INVALID_ADDRESS
packet 65536 OK OK PACKET_TOO_LARGE
native 262144 OK OK TOO_LARGE
local 65536 OK OK TOO_LARGE
peer 131072 OK OK TOO_LARGE
receipt 4096 OK OK TOO_LARGE
```

I compared examples.json byte for byte with the December 23 handoff,
checked both schemas with Draft202012Validator, validated each example
and embedded packet, then applied each negative edit to a fresh copy.
Cases 8 and 14 require private-field filtering and extension negotiation.
The Python vector tests verified every expected error code. A Node script
independently checked profile, ACK requirements, parent IDs and origins,
reversed parties and URL encodings. Each guide block ran in a fresh
namespace.

```text
examples identical
schemas=2 examples= 9 packets= 2
invalid cases= 14 requiring profile rules= [(8, 'INVALID_PAYLOAD'), (14, 'UNSUPPORTED_OPERATION')]
JS address encodings 2 transitions 9 parents 6
guide block 1 PASS
guide block 2 PASS
```

## Findings

**Major, fixed and reverified.** Set task.payload.packet.data in the
portable task to `{"privateNotes":["local"]}`, validate the message,
then export with LegacyAdapter.to_legacy. The first probe printed the
exported field. The same probe after correction printed the failure code.

```text
{'privateNotes': ['local']}
INVALID_PAYLOAD
```

The regression test test_private_fields_never_leave_packet_boundaries
exercises four field spellings and checks that rejected operations leave
no mapping rows. Hosts still decide what content may be shared.

**Numeric precision limit.** Binary64 decoding can map distinct decimal
tokens to the same value before replay comparison. I replaced the same
task packet's data with the numeric tokens `0.0` and `1e-500` in separate
inputs and compared re-encoded envelopes. The probe printed

```text
underflow collision True
```

Use strings for exact values as the integration guide directs. The
duplicate check compares decoded numbers, so spelling or precision lost
during binary64 conversion cannot establish a conflict.

## Regression evidence

Both runs of the corrected mailbox suite passed. Pytest emitted a
pytest-asyncio deprecation warning about the unset fixture loop scope.
The separate Core run skipped three optional protobuf tests.

```text
$ python -m pytest -o addopts= -p no:cacheprovider -q tests/mailbox
........................................................................ [ 38%]
........................................................................ [ 77%]
.........................................                                [100%]
185 passed in 0.11s
$ python -m pytest -o addopts= -p no:cacheprovider -q -rs tests/core
.......................................sss.........                      [100%]
=========================== short test summary info ============================
SKIPPED [1] tests/core/test_serialization.py:156: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:174: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:182: protobuf is not installed
48 passed, 3 skipped in 0.03s
```

This report covers offline protocol QA. Security review, deployment,
network identity and host transaction durability are outside this run.
