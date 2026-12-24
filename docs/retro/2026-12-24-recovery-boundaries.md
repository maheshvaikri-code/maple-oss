# Recovery retrospective

The partition test made the uncertain commit window observable by keeping
the control channel alive when the task connection failed. Preserve this
separation in future trials. Enforce negative promotion cases with both
a wrong cluster and a paused standby. Run a disk initialization check
before admission. QEMU's threaded I/O failed within the task budget and
native asynchronous I/O succeeded without raising the cap.

An abrupt database exit, abrupt guest loss and a physical storage crash
have different failure boundaries. Record the exact boundary and where
the observer and storage controller survived for each qualification.
