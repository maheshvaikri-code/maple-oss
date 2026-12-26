# Phase 2 retrospective

A green suite missed a second body read on inherited handlers and acceptance of conflicting content types. Independent checks reproduced both with a disposable TLS client. Keep raw HTTP framing cases alongside normal client calls and check store state as well as response status. Phase 3 should apply the same malformed-input suite across hosts, including duplicate keys, size limits and unexpected fields.
