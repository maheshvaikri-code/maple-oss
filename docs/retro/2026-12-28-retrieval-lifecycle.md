# Phase 40 retrospective

A valid digest over every logical record did not establish that the SQLite lookup index could apply a deletion correctly. Test physical index damage independently of row changes. Preserve the distinction between an interrupted transaction, which must retain the prior committed version, and a committed retirement, which must survive reopening.

The local design trades a bounded scan and fresh ranking for simple revocation semantics. Larger corpora need separate measurements. An external authority for the latest checkpoint and a retirement process for historical backups are prerequisites for broader recovery claims.
