# Pool trial procedure

T1 uses a Mac-only external test against the installed kit with private
Unix sockets. T2 uses the previous reviewed transient launcher, frozen
wheel and pinned Linux dependencies. One isolated unit, no shared host
changes, and no public listener. Recheck host identity and limits before
execution. Use verified TLS and SCRAM for sender and runner. Stop on
unexpected identity, timeout or mismatch. T3 checks the unit and tunnel
after exit and records observations alongside independent review. Keep
temporary launch credentials outside all evidence. No product change.
