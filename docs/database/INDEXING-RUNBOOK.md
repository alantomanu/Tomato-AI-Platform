# Database indexing runbook

Operational guide for PostgreSQL indexes in this boilerplate. Extend as product tables grow.

## Principles

1. Index foreign keys and columns used in `WHERE`, `JOIN`, and `ORDER BY` on hot paths.
2. Prefer composite indexes that match query filter order (equality columns first, then range/sort).
3. Avoid redundant indexes that duplicate a unique constraint or a left-prefix of another index.
4. Review index usage with `pg_stat_user_indexes` before dropping.

## Workflow

1. **Identify** slow queries from APM or `pg_stat_statements` (enable in non-prod first).
2. **Propose** index in an Alembic migration under `apps/api/migrations/versions/`.
3. **Validate** with `EXPLAIN (ANALYZE, BUFFERS)` on representative data volume.
4. **Deploy** during a maintenance window for large tables; use `CREATE INDEX CONCURRENTLY` when required.
5. **Verify** plan change and monitor bloat / write amplification.

## Checklist (new index)

- [ ] Migration name and revision chain updated
- [ ] Index name follows `ix_<table>_<columns>` convention
- [ ] Downgrade drops the index
- [ ] No duplicate of existing PK/UK
- [ ] Documented in this runbook if non-obvious (partial indexes, expression indexes)

## Boilerplate tables

Core auth and platform tables are created by baseline migrations. Add indexes when listing or filtering by `tenant_id`, `client_id`, `email`, or `created_at` at scale.

## References

- [PostgreSQL: Indexes](https://www.postgresql.org/docs/current/indexes.html)
- Project migrations: `apps/api/migrations/`
