# ADR 223 · Transactional installation and version allocation

Accepted for local qualification. Data and security governance require retaining existing records and ownership boundaries, rejecting incompatible metadata and keeping SQL diagnostics private. File ownership and trusted database administrators remain prerequisites. No risk waivers.

Use a private StateStore clock table with a version and high-water mark, seeded from current rows in a write transaction. Allocate under the same SQLite write lock as the condition and data change. A process lock alone cannot protect a database shared between clients. Quiesce prior writers during upgrade. A missing key can be created without a version or with zero. A positive version identifies an existing row.

Use the application DDL as the reference for dedicated SQLite files. Keep existing file format versions where the schema has not changed. Serialize PostgreSQL installation with its existing advisory lock and record a numbered checksum of ordered inputs. A missing ledger on a legacy database requires a successful full installation. Existing SQL stays immutable. No automatic downgrade or backfill of application data.
