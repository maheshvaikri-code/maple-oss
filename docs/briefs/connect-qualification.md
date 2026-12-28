# Phase 39 · Connect qualification

An operator needs reproducible evidence that all three shipped local lookup handlers return the correct row, distinguish a miss and reject malformed data. Execute each in its own fresh interpreter with synthetic data only. Require failure on worker failure, timeout, unexpected output or contract drift. Protect logs and keep existing declaration checks pure. Also exercise the installed wheel under hosted Docker restrictions. No public API, service, credentials, installation changes, partner access, arbitrary plugin loading or production certification.
