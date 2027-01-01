# Agent Harness retrospective · 30 December 2026

The local implementation reused native agent turns and isolated the synthetic provider without process-wide registry changes. The test and execution harnesses remain separate. The approval boundary needed an additional correction during review.

The first implementation treated readable replay as equivalent to released results. Tests proved the order of actions but initially observed only successful output. That allowed result text to escape through history and duplicate requests. The host now filters every runner projection before it crosses the API. Keep paired runner and reviewer checks for every new response path. Never rely on a hidden browser control for confidentiality.

Full collection caught duplicate test module names that isolated runs missed. Keep execution harness tests in their own package. The CI Web launcher now exercises the Studio flow, including dropped responses and withheld text. Continue distinguishing local concurrency measurements from deployment capacity.

The [qualification record](../qa/agent-harness.md) preserves the limits. No change to repository doctrine or production policy was made.
