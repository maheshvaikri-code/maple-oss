# Studio graph restart recovery

A Studio operator needs to recover a registered synthetic run after closing the launcher without repeating an effect or carrying a session credential into another session.

1. Prove an unchanged launch still discards execution data. Keep ordinary graph homes and other exercises independent of the recovery option.
2. Recover the exact run identifier, checkpoint and event history across separate launches. Block new submissions and processing until the matching version is independently approved.
3. Reject old reviewer credentials and stale approval requests. Do not retry uncertain effects. Preserve duplicate suppression and retired plans.
4. Reject unsafe storage and mismatched environments. Keep development, staging and other Studio workflows isolated. Provide operator instructions and rollback evidence.

No production changes, real effects, public deployment or credential reuse. External trials require a separately identified target and site authorization.
