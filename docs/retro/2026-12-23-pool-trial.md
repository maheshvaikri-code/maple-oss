# Pool trial retrospective · December 23

The [trial](../qa/pool-trial.md) covered local recovery and KVM execution
in separate environments. Three sequential KVM jobs ended with zero OOM
kills. No application change was needed.

The first authentication check lost diagnostic specificity because the
client intentionally hides driver errors. Add a server-side failure check
and positive-control login to future synthetic test procedures. A second
isolated job supplied this evidence and verified grant withdrawal. Never
copy raw database logs into the verification report.

Retain the separation between local promotion and cross-host dispatch.
The next gate requires a live independent writer fence and Linux build
agreement. An observer report or a lost SSH connection cannot substitute
for either. No doctrine or CI changes were made.
