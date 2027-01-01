# Worker shutdown change

Use the normal local launcher with a matching checkout and synthetic inputs. Stop existing sessions normally before switching builds. Workers created by earlier launchers retain the earlier behavior. Roll back by switching to the previous build for a fresh disposable session. No schema or deployment migration is required for parent-loss detection.
