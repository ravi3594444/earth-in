"""Run on a disposable PostgreSQL database, never a shared or live database."""
import asyncio
import os
from pathlib import Path
from uuid import uuid4
from datetime import UTC, datetime, timedelta

import asyncpg
import pytest
from google.adk.events import Event, EventActions
from google.adk.sessions import DatabaseSessionService

from cloudy.foundation.evidence import AdmissionContext, AdmissionError, EvidenceReceipt
from cloudy.foundation.store import publish_receipt, tenant_transaction

DSN = os.environ.get("CLOUDY_DISPOSABLE_TEST_DSN")
pytestmark = pytest.mark.skipif(not DSN, reason="disposable PostgreSQL not configured")
MIGRATION = Path(__file__).parent / "migrations" / "001_initial_cloudy_v2.sql"

A, B, U, V, AREA, OTHER_AREA, C, OTHER_C, RUN = [uuid4() for _ in range(9)]


async def exercise():
    conn = await asyncpg.connect(DSN)
    try:
        # Explicit opt-in plus refuse a database containing any application schema.
        assert await conn.fetchval("SELECT current_database()") == "cloudy_test"
        assert not await conn.fetchval(
            "SELECT EXISTS(SELECT 1 FROM pg_namespace WHERE nspname IN ('cloudy_app','adk_runtime'))"
        )
        await conn.execute("CREATE ROLE cloudy_app_runtime NOLOGIN NOBYPASSRLS")
        await conn.execute("CREATE ROLE cloudy_adk_runtime NOLOGIN NOBYPASSRLS")
        await conn.execute(MIGRATION.read_text())
        await conn.execute("INSERT INTO cloudy_app.tenant(tenant_id) VALUES($1),($2)", A, B)
        await conn.execute(
            "INSERT INTO cloudy_app.member(tenant_id,user_id,role) VALUES($1,$2,'owner'),($3,$4,'owner')",
            A,U,B,V,
        )
        await conn.execute(
            "INSERT INTO cloudy_app.area(tenant_id,id,owner_user_id) VALUES($1,$2,$3),($4,$5,$6)",
            A,AREA,U,B,OTHER_AREA,V,
        )

        async def as_tenant(tenant, sql, *args):
            async with conn.transaction():
                await conn.execute("SET LOCAL ROLE cloudy_app_runtime")
                if tenant is not None:
                    await conn.fetchval("SELECT set_config('cloudy.tenant_id',$1,true)", str(tenant))
                return await conn.execute(sql, *args)

        assert await as_tenant(A, "INSERT INTO cloudy_app.conversation(tenant_id,id,owner_user_id,kind) VALUES($1,$2,$3,'main')", A,C,U) == "INSERT 0 1"
        assert await as_tenant(B, "INSERT INTO cloudy_app.conversation(tenant_id,id,owner_user_id,kind) VALUES($1,$2,$3,'main')", B,OTHER_C,V) == "INSERT 0 1"
        assert await as_tenant(A, "UPDATE cloudy_app.conversation SET title='own' WHERE id=$1", C) == "UPDATE 1"
        assert await as_tenant(A, "UPDATE cloudy_app.conversation SET title='foreign' WHERE id=$1", OTHER_C) == "UPDATE 0"
        assert await as_tenant(A, "DELETE FROM cloudy_app.conversation WHERE id=$1", OTHER_C) == "DELETE 0"
        with pytest.raises(asyncpg.InsufficientPrivilegeError):
            await as_tenant(A, "INSERT INTO cloudy_app.conversation(tenant_id,id,owner_user_id,kind) VALUES($1,$2,$3,'subchat')", B,uuid4(),V)
        with pytest.raises(asyncpg.InsufficientPrivilegeError):
            await as_tenant(None, "INSERT INTO cloudy_app.conversation(tenant_id,id,owner_user_id,kind) VALUES($1,$2,$3,'subchat')", A,uuid4(),U)
        with pytest.raises(asyncpg.ForeignKeyViolationError):
            await as_tenant(A, "INSERT INTO cloudy_app.conversation(tenant_id,id,owner_user_id,kind,parent_id) VALUES($1,$2,$3,'subchat',$4)", A,uuid4(),U,OTHER_C)
        assert await as_tenant(A, "INSERT INTO cloudy_app.run(tenant_id,id,user_id,conversation_id,kind,request_key,request_sha256,deadline_at) VALUES($1,$2,$3,$4,'chat','request','" + "a"*64 + "',now()+interval '1 hour')", A,RUN,U,C) == "INSERT 0 1"
        with pytest.raises(asyncpg.UniqueViolationError):
            await as_tenant(A, "INSERT INTO cloudy_app.run(tenant_id,id,user_id,conversation_id,kind,request_key,request_sha256,deadline_at) VALUES($1,$2,$3,$4,'chat','request','" + "a"*64 + "',now()+interval '1 hour')", A,uuid4(),U,C)
        assert await as_tenant(A, "INSERT INTO cloudy_app.run_event(tenant_id,run_id,seq,event_type,payload) VALUES($1,$2,1,'run.succeeded','{}')", A,RUN) == "INSERT 0 1"
        with pytest.raises(asyncpg.UniqueViolationError):
            await as_tenant(A, "INSERT INTO cloudy_app.run_event(tenant_id,run_id,seq,event_type,payload) VALUES($1,$2,2,'run.failed','{}')", A,RUN)
        with pytest.raises(asyncpg.InsufficientPrivilegeError):
            await as_tenant(A, "UPDATE cloudy_app.run_event SET payload='{}' WHERE run_id=$1", RUN)
        # Verify pooled physical-session context is reset after a transaction, as well as bad context.
        for tenant, expected in [(A, 1), (B, 1), (None, 0), ("invalid", 0)]:
            async with conn.transaction():
                await conn.execute("SET LOCAL ROLE cloudy_app_runtime")
                if tenant is not None:
                    await conn.fetchval("SELECT set_config('cloudy.tenant_id',$1,true)", str(tenant))
                assert await conn.fetchval("SELECT count(*) FROM cloudy_app.conversation") == expected
        # Private schema and ADK schema privileges must remain isolated.
        async with conn.transaction():
            await conn.execute("SET LOCAL ROLE cloudy_app_runtime")
            assert not await conn.fetchval("SELECT has_schema_privilege(current_user,'adk_runtime','USAGE')")
        async with conn.transaction():
            await conn.execute("SET LOCAL ROLE cloudy_adk_runtime")
            assert not await conn.fetchval("SELECT has_schema_privilege(current_user,'cloudy_app','USAGE')")
        # Real typed publication through the application persistence function.
        version, another = uuid4(), uuid4()
        digest = "c" * 64
        await as_tenant(A, """
            INSERT INTO cloudy_app.area_version
              (tenant_id,id,area_id,revision,geometry,geometry_sha256,area_m2,boundary_source,consent_version)
            VALUES($1,$2,$3,1,'{}',$4,5000,'synthetic','v1')
            """, A, version, AREA, digest)
        await as_tenant(A, """
            INSERT INTO cloudy_app.area_version
              (tenant_id,id,area_id,revision,geometry,geometry_sha256,area_m2,boundary_source,consent_version)
            VALUES($1,$2,$3,2,'{}',$4,5000,'synthetic','v1')
            """, A, another, AREA, "d"*64)
        await as_tenant(A, "UPDATE cloudy_app.run SET area_version_id=$1,status='running' WHERE id=$2", version,RUN)
        now = datetime(2026, 12, 24, 8, tzinfo=UTC)
        scope = AdmissionContext(tenant_id=A,run_id=RUN,area_version_id=version,
                                 geometry_sha256=digest,scope="region",now=now,strict_as_of=now)
        receipt = EvidenceReceipt(
            tenant_id=A,run_id=RUN,area_version_id=version,geometry_sha256=digest,
            evidence_id=uuid4(),metric="mean_ndvi",kind="observation",value=.313,unit="1",
            dataset="sentinel-2-l2a",asset_id="synthetic",revision="1",asset_sha256="a"*64,
            license_class="commercial_ok",observed_at=now-timedelta(days=1),
            available_at=now-timedelta(days=1),retrieved_at=now,scope="region",
            quality="usable",calibrated=True,native_spacing_m=10,output_spacing_m=10,
            total_cells=100,usable_cells=75,
        )

        async def setup(runtime):
            await runtime.execute("SET ROLE cloudy_app_runtime")

        async with asyncpg.create_pool(DSN,min_size=1,max_size=1) as owner_pool:
            with pytest.raises(RuntimeError,match="unsafe database"):
                async with tenant_transaction(owner_pool,A):
                    raise AssertionError("owner should never enter")
        async with asyncpg.create_pool(DSN,min_size=1,max_size=1,setup=setup) as pool:
            async with tenant_transaction(pool,A) as runtime:
                cid, published = await publish_receipt(runtime,scope,receipt)
                assert published.value == .313
                assert await runtime.fetchval("SELECT (claim->>'value')::float8 FROM cloudy_app.claim WHERE id=$1",cid) == .313
                with pytest.raises(asyncpg.UniqueViolationError):
                    await publish_receipt(runtime,scope,receipt)
                assert await runtime.fetchval("SELECT count(*) FROM cloudy_app.claim")==1
                wrong_scope = scope.model_copy(update={"area_version_id":another,"geometry_sha256":"d"*64})
                wrong_receipt = receipt.model_copy(update={"area_version_id":another,"geometry_sha256":"d"*64,"evidence_id":uuid4()})
                with pytest.raises(AdmissionError,match="run or area"):
                    await publish_receipt(runtime,wrong_scope,wrong_receipt)
            async with tenant_transaction(pool,B) as runtime:
                assert await runtime.fetchval("SELECT count(*) FROM cloudy_app.claim")==0
                with pytest.raises(AdmissionError,match="run or area"):
                    await publish_receipt(runtime,scope,receipt)
            async with pool.acquire() as runtime:
                assert await runtime.fetchval("SELECT count(*) FROM cloudy_app.claim")==0
            await as_tenant(A,"UPDATE cloudy_app.run SET cancel_requested=true WHERE id=$1",RUN)
            async with tenant_transaction(pool,A) as runtime:
                with pytest.raises(AdmissionError,match="run or area"):
                    await publish_receipt(runtime,scope,receipt.model_copy(update={"evidence_id":uuid4()}))
        # Database constraints reject a forged JSON receipt with mismatched IDs.
        with pytest.raises(asyncpg.CheckViolationError):
            await as_tenant(A, """
              INSERT INTO cloudy_app.evidence_receipt
              (tenant_id,id,run_id,area_version_id,schema_version,receipt)
              VALUES($1,$2,$3,$4,'earth-evidence.v1','{}')
              """, A,uuid4(),RUN,version)
        # Actual pinned ADK service in its own schema, not a simulated table.
        service = DatabaseSessionService(
            db_url=DSN.replace("postgresql://","postgresql+asyncpg://",1),
            connect_args={"server_settings": {"search_path":"adk_runtime,pg_catalog",
                                               "role":"cloudy_adk_runtime"}},
        )
        try:
            session = await service.create_session(app_name="cloudy",user_id="synthetic-tenant-user",session_id="first-run")
            stamp = now.timestamp()
            for event in [
                Event(author="test",timestamp=stamp),
                Event(author="test",timestamp=stamp,actions=EventActions(state_delta={"count":1})),
                Event(author="test",timestamp=stamp+1),
            ]:
                await service.append_event(session,event)
            stored = await service.get_session(app_name="cloudy",user_id="synthetic-tenant-user",session_id="first-run")
            assert len(stored.events)==3 and stored.state["count"]==1
        finally:
            await service.close()
        assert await conn.fetchval("SELECT count(*) FROM pg_tables WHERE schemaname='adk_runtime'") > 0
        assert await conn.fetchval("SELECT count(*) FROM pg_tables WHERE schemaname='public'") == 0
        audit = Path(MIGRATION.parent / "audit_cloudy_v2.sql").read_text()
        assert await conn.fetch(audit) == []
        # Catalog guard catches future NULL tenant columns and DB-side
        # timestamp triggers before any deployment. Changes are rolled back.
        tx=conn.transaction()
        await tx.start()
        try:
            await conn.execute("CREATE TABLE cloudy_app.bad_tenant(tenant_id uuid,id uuid PRIMARY KEY)")
            await conn.execute("ALTER TABLE cloudy_app.bad_tenant ENABLE ROW LEVEL SECURITY")
            await conn.execute("ALTER TABLE cloudy_app.bad_tenant FORCE ROW LEVEL SECURITY")
            assert any(r["object"]=="bad_tenant" and "nullable" in r["violation"]
                       for r in await conn.fetch(audit))
            await conn.execute("""
                CREATE TABLE adk_runtime.fake_session(id uuid PRIMARY KEY,updated_at timestamptz);
                CREATE FUNCTION adk_runtime.bad_clock() RETURNS trigger LANGUAGE plpgsql AS $$
                BEGIN NEW.updated_at=now(); RETURN NEW; END; $$;
                CREATE TRIGGER bad_clock BEFORE UPDATE ON adk_runtime.fake_session
                FOR EACH ROW EXECUTE FUNCTION adk_runtime.bad_clock();
            """)
            assert any(r["object"]=="fake_session.bad_clock" and "trigger" in r["violation"]
                       for r in await conn.fetch(audit))
        finally:
            await tx.rollback()
        assert await conn.fetch(audit) == []
    finally:
        await conn.close()


def test_actual_schema_and_isolation():
    asyncio.run(exercise())
