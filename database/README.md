# Database — TestFlow

PostgreSQL 16/17 initialization scripts and database notes.

- Schema migrations are version-controlled exclusively via **Alembic** under `backend/alembic/versions/` (`NFR-008`).
- `init/01_extensions.sql` enables `pgcrypto` (for UUID generation helpers if needed) when Docker creates a fresh `pgdata` volume.
- Never place real passwords, dumps containing personal data, or production credentials inside this folder.

