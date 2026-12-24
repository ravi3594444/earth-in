-- Returns violations, not a success count. Run with migration/audit identity.
-- Distinguish deliberately public source metadata from tenant tables.
WITH private_tables AS (
    SELECT c.oid, c.relname, c.relrowsecurity, c.relforcerowsecurity
    FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
    WHERE n.nspname='cloudy_app' AND c.relkind='r' AND c.relname<>'source_descriptor'
), foreign_keys AS (
    SELECT c.conname, t.relname,
      EXISTS (
        SELECT 1 FROM unnest(c.conkey,c.confkey) AS k(src,dst)
        JOIN pg_attribute a ON a.attrelid=c.conrelid AND a.attnum=k.src
        JOIN pg_attribute b ON b.attrelid=c.confrelid AND b.attnum=k.dst
        WHERE a.attname='tenant_id' AND b.attname='tenant_id'
      ) AS tenant_join
    FROM pg_constraint c JOIN private_tables t ON c.conrelid=t.oid
    WHERE c.contype='f'
)
SELECT relname AS object, 'missing FORCE RLS' AS violation
FROM private_tables WHERE NOT (relrowsecurity AND relforcerowsecurity)
UNION ALL
SELECT t.relname, 'tenant_id missing or nullable'
FROM private_tables t WHERE NOT EXISTS (
    SELECT 1 FROM pg_attribute a WHERE a.attrelid=t.oid AND a.attname='tenant_id'
      AND a.attnotnull AND NOT a.attisdropped
)
UNION ALL
SELECT relname||'.'||conname, 'foreign key missing tenant join'
FROM foreign_keys WHERE NOT tenant_join
UNION ALL
SELECT c.relname||'.'||t.tgname, 'ADK session trigger must be reviewed'
FROM pg_trigger t JOIN pg_class c ON c.oid=t.tgrelid
JOIN pg_namespace n ON n.oid=c.relnamespace
WHERE n.nspname='adk_runtime' AND NOT t.tgisinternal
  AND (t.tgtype & 2)=2 AND (t.tgtype & 16)=16
UNION ALL
SELECT r.rolname, 'runtime role has elevated privilege'
FROM pg_roles r WHERE r.rolname IN ('cloudy_app_runtime','cloudy_adk_runtime')
AND (r.rolsuper OR r.rolbypassrls OR r.rolcreaterole)
ORDER BY 1,2;
