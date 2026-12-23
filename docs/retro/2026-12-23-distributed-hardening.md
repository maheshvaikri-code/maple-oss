# Distributed hardening retrospective · December 23

G0–G7 covered a local development increment for phases 1–5. The user
left phase 6 open. The independent service tests and a combined handoff
caught different problems. Keep both.

- A trailing newline passed the artifact digest check. The validator
  accepted an end anchor before the final newline, and existing cases
  omitted that boundary. The constructor and wire validator now use
  fullmatch and share a regression.
- A live integration test originally required a service missing from
  the database job. The test belonged to two service suites but only one
  service was provisioned there. Pinned prerequisites and a CI contract
  test now accompany the existing zero-skip guard.
- The installed test set produced marker warnings when staged without
  the project settings. Include the settings when testing outside the
  checkout. Verify the module path points to the installed wheel.

For future cross-service tests, map each marker to prerequisites in every
collecting workflow. Keep explicit coverage for missing prerequisites.
The live lab cannot demonstrate independent power or network failure.
