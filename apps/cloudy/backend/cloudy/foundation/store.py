"""Transactional evidence publication (server-only, no model or HTTP access)."""
from contextlib import asynccontextmanager
from uuid import UUID, uuid4

import asyncpg

from .evidence import AdmissionContext, AdmissionError, Claim, EvidenceReceipt, derive_claim


@asynccontextmanager
async def tenant_transaction(pool: asyncpg.Pool, tenant_id: UUID):
    """Use an app runtime login, not migration owner or bypass-RLS identity."""
    async with pool.acquire() as conn:
        async with conn.transaction():
            allowed = await conn.fetchval(
                """
                SELECT NOT (rolsuper OR rolbypassrls OR rolcreaterole)
                  AND pg_has_role(current_user, 'cloudy_app_runtime', 'MEMBER')
                  AND NOT pg_has_role(current_user, 'cloudy_adk_runtime', 'MEMBER')
                  AND NOT EXISTS (
                    SELECT 1 FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
                    WHERE n.nspname='cloudy_app' AND c.relkind='r'
                    AND pg_has_role(current_user,c.relowner,'MEMBER')
                  )
                FROM pg_roles WHERE rolname=current_user
                """
            )
            if not allowed:
                raise RuntimeError("unsafe database runtime identity")
            await conn.fetchval("SELECT set_config('cloudy.tenant_id',$1,true)", str(tenant_id))
            yield conn


async def publish_receipt(
    conn: asyncpg.Connection, ctx: AdmissionContext, receipt: EvidenceReceipt
) -> tuple[UUID, Claim]:
    """Atomically publish an admitted receipt and its deterministic claim.

    Caller authenticates user and authorizes run/area before entry. The database
    still verifies tenant, run, geometry version, and immutable digest. This
    cannot be a tool exposed to the model. Retried inserts cannot silently
    overwrite the first receipt; idempotent operation fencing follows in T2.
    """
    if not conn.is_in_transaction():
        raise RuntimeError("publication requires a scoped transaction")
    claim = derive_claim(ctx, receipt)
    row = await conn.fetchrow(
        """
        SELECT a.geometry_sha256
        FROM cloudy_app.run r JOIN cloudy_app.area_version a
          ON (a.tenant_id,a.id)=(r.tenant_id,r.area_version_id)
        WHERE r.tenant_id=$1 AND r.id=$2 AND a.id=$3
          AND r.status='running' AND NOT r.cancel_requested
        FOR SHARE OF r
        """,
        ctx.tenant_id, ctx.run_id, ctx.area_version_id,
    )
    if row is None or row["geometry_sha256"] != ctx.geometry_sha256:
        raise AdmissionError("run or area version not authorized for publication")
    claim_id = uuid4()
    # A nested transaction/savepoint ensures partial inserts are rolled back
    # even if the caller handles a publication exception within the outer tx.
    async with conn.transaction():
        await conn.execute(
            """
            INSERT INTO cloudy_app.evidence_receipt
              (tenant_id,id,run_id,area_version_id,schema_version,receipt)
            VALUES ($1,$2,$3,$4,$5,$6::jsonb)
            """, ctx.tenant_id, receipt.evidence_id, ctx.run_id, ctx.area_version_id,
            receipt.version, receipt.model_dump_json(),
        )
        await conn.execute(
            """
            INSERT INTO cloudy_app.claim
              (tenant_id,id,run_id,evidence_id,schema_version,claim)
            VALUES ($1,$2,$3,$4,$5,$6::jsonb)
            """, ctx.tenant_id, claim_id, ctx.run_id, receipt.evidence_id,
            claim.version, claim.model_dump_json(),
        )
    return claim_id, claim
