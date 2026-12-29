# Decision: support both SQLite and Postgres

Date: 2026-12-29
Status: proposed

## Choice

- **Postgres** for many servers or many tenants (a tenant is one company that
  uses Zethus).
- **SQLite** for a laptop, or one company on one server.
- **SQLAlchemy Core** to talk to both. It is a Python library that sends our own
  SQL to either database. We do not use its ORM, the part that writes the SQL.
- **Alembic** to create and change the tables. Each change is one numbered file in
  `migrations/versions/`. The server does not change tables by itself.

## Why

- SQLite works on only one machine. With Postgres, many servers can write at the
  same time.
- Postgres can hide the rows of other tenants by itself (row-level security).
  MySQL cannot.
- SQLAlchemy handles the differences in connections and query values, so we
  write each query once.

## Tenants

- All tenants use the same tables, with a `tenant_id` column and row-level
  security. This is only for Postgres.
- Each tenant has its own webhook token, and each user belongs to one tenant.
- A company that needs its own database gets its own Zethus server.

## Cost

Every table change must be tested on two databases.
