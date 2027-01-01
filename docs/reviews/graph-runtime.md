# Registered execution review

G4 code review identified stale next-step metadata in reconciliation and closed runs. The new projection test reproduced the issue on all three inputs. Studio now reports a next node only on an active ready, leased or approval-pending run. The focused suite returned `5 passed in 2.31s`.

Independent security review cleared isolated qualification. The database checks the capability, pin and worker registration. The observer grant has no approval privilege. The operator controls the executable image. Each listener shares a database principal across sessions. Review authentication, artifact integrity, retention and tenancy before any wider deployment. No dependency change. The installed-package audit used an explicit inventory with dependency resolution disabled.

Independent G5 repeated the browser path, reviewed both themes and tested input limits, including the 10000 approval threshold. No blocking findings. See the [recorded evidence](../qa/graph-runtime.md).
