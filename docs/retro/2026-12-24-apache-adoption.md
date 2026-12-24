# Distribution retrospective

The Python attribution check missed 34 modules before the migration.
Keep its creator checks separate from the license digest. Inspect the
actual wheel, source distribution and npm tarball. The npm package
ships independently and needs real copies of the two distribution files.
The negative test in the [independent review](../qa/apache-adoption-independent.md)
demonstrates that a single changed byte breaks the consistency check.
