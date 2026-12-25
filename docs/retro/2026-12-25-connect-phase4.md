# Phase 4 retrospective

The real PostgreSQL trial showed why a catalog result must describe visible columns. A restricted role saw two of three columns and no entry for the hidden table. Keep this trial when changing SQL bindings or the audit path.

The GCS check showed a difference between a safe general string bound and a provider-specific decimal width. Test zero padding and numeric overflow separately. Provider fixtures exercise request construction and projection. Keep live account qualification separate.
