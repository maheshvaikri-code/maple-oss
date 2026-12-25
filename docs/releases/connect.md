# MAPLE Connect · private preview handoff

- [x] Independent Project Reviewer approved local G6 entry through 71d2322. See [results](../qa/connect.md) and [review](../reviews/connect.md).
- [x] Built the wheel offline from c24797e with a staging-only development version 2.3.0.dev0+connect.c24797e. The checkout version remains unchanged.
- [x] Bundled the wheel, Connect source excerpts, tests, diagrams, results, license and operator instructions. Verified ZIP integrity and reran the included quickstart from a fresh extraction. The private installer uses an isolated target and assumes MAPLE dependencies already exist.
- [x] Roll back by closing the isolated shell and retiring the private workspace. The baseline checkout still loads version 2.2.0. Disposable services stopped.
- [ ] Public release remains out of scope. A complete final-commit matrix, current dependency audit, resolution of the pre-existing Observe attribution check and separate publication authorization remain open.

Private delivery digest

```text
83abb562817b37e1595442b826b4125e47992fd14640e7e85c4c20e39dba1d88  dist/maple-connect-c24797e.zip
```
