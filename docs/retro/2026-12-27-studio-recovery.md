# Phase 23 retrospective • 27 December 2026

## Outcome

The same verified source archive supplied the local and monitored exercises. Gateway-only and combined recovery each replayed the one unsettled job. Writer-only recovery kept the original answer and epoch. No production database was used.

## What changed

Phase 22 left uncertainty over the precise revision used during the physical run. This time the builder named a full commit, the verifier checked the exact archive before extraction, and the supervisor checked both worker payloads at admission. Keep the archive, revision, private wrapper digest and execution evidence together. The worker check is an integrity comparison over authenticated pipes, not attestation of the operating system.

## Failure and cause

The first worker test failed despite an empty launch environment. macOS populated the interpreter environment with a system encoding value. The worker assumed an empty environment after startup because the parent supplied one. That assumption conflated process launch with interpreter initialization. The test matrix had not captured platform-generated entries. The corrected preamble permits only the two encoding keys, clears them and refuses credential contamination. Independent QA measured zero remaining entries.

## Follow-up

Keep the contamination and stopped-writer regression tests in the disposable suite. For a future site-loss qualification, require an independent physical supervisor and storage fence, plus direct measurement from a surviving client. No change to doctrine, production capacity or soak policy.
