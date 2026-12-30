# README journey security review

**G5 sign-off for 4156b6a4..0fb78e77.** No blocking findings. Both commits stay within the documentation plan. A local pattern scan of the commit patches and three changed files returned `0` matches for common token formats, private key headers and embedded HTTP credentials. No runtime, input handling or dependency changes. No external audit or site calls.

**Low severity, README.md line 73.** The walkthrough keeps role keys out of URLs and explains shutdown, but drops the private terminal warning before launch. Both keys appear in terminal output. Restore that warning before the command and remind readers to use synthetic data, as in [the Workspace guide](../workspace.md).
