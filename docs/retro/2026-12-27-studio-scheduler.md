# Phase 21 retrospective • December 27, 2026

G0–G7 completed for a private synthetic checkout. Independent review caught a recovery defect before acceptance. No external release or deployment.

## Why the original standby accepted local execution

The recovery command treated missing worker configuration as local mode. It compared the batch and placement policy only. The database stored logical labels without their transport identity. The design assumed the operator would repeat the same flags. The first tests used a single execution mode throughout recovery.

The regression now changes the mode, endpoint and key separately and checks the original reservation. Keep this negative matrix for every future checkpoint with selectable transports. Propose adding transport identity to the recovery checklist in the resilience guidance. No doctrine edit applied.

## Operational lessons

Retain separate local and physical exercises. Loopback SSH let the team check host authentication, while the monitored worker trial proved one actual reassignment. Neither establishes physical control-plane recovery. Future lifecycle work should expose remaining lease time and distinguish admission approval from a running controller. Keep audit retention and physical fencing explicit before production qualification.
