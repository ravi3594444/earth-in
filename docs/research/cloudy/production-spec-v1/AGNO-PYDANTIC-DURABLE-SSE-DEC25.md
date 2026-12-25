# Durable SSE replay after Redis buffer expiry — 25 Dec 2026
Research-only extension of [two-replica proof](AGNO-PYDANTIC-MULTI-REPLICA-DEC25.md), same exact runtime, no paid calls, no production modifications. [P0 #8](https://github.com/ravi3594444/earth-in/issues/8).

After A's actual completed run and shared Redis terminal status, delete only its four event keys from the freshly started disposable test Redis (simulating expiry, not waiting default TTL). Confirm keys absent. On B, resume from last applied index 1, forcing actual PostgreSQL fallback. Guard sets `store_events=True, events_to_skip=[]`; in this fixture content is controlled, known-safe synthetic milestones. A production implementation should persist validated event schema and canonical state, not indiscriminately collect tokens or reasoning.

| Scenario | Live catch-up | Replay after ephemeral keys absent | Result |
|---|---|---|---|
| Explicit persistence | source-1, source-2, source-3, final | source-2, source-3, final, indexes 2–5, one terminal | Pass |
| Mutation: default external-agent event skip policy | same perfect live stream | no content events, only RunCompleted index 5, stored aggregate content still exists | Red |
| Restore | same | same correct replay | Pass |

Named `DURABLE_REPLAY_AFTER_BUFFER_EXPIRY` failed when default `events_to_skip=None` caused RunContent exclusion; HTTP200 and valid stored final content both remained. Exit 0/1/0, Ruff green, SHA256 `f01488def1a49d9fcb676955872bf35a8fe9da4861dcba9afdf15ba2ba6321f6`. Restored cross-replica cancellation also preserved exactly one effect. This is documented framework configuration behavior, not upstream defect. Durable replay is proven only after terminal commit, not while worker/Redis is unavailable during active research. The production fallback must be deliberate: exact ordered replay of safe progress where persisted, or explicit full snapshot/reset protocol with cursor, never a silently incomplete stream. Evidence still authoritative in Postgres; SSE is a representation, not the evidence store.

### Sanitized raw receipts
```text
expiry-pass
{"stage": "resume", "contents": ["source-1", "source-2", "source-3", "final"], "indexes": [0, 1, 2, 3, 4, 5], "resume_from": 1, "reconnected_replica": "B", "owner_worker": "A", "foreign_resume_http": 404, "replica_processes_distinct": true, "seconds": 0.18}
{"stage": "expired_buffer", "deleted_test_keys": 4, "archived_content": ["source-2", "source-3", "final"], "archived_indexes": [2, 3, 4, 5], "events": ["replay", "RunContent", "RunContent", "RunContent", "RunCompleted"], "stored_run_content": "source-1source-2source-3final"}
{"stage": "cancel", "foreign_http": 404, "owner_http": 200, "status": "CANCELLED", "committed_effect_steps": [1], "tail_event_types": ["subscribed", "RunCancelled"], "seconds_to_terminal_and_tail": 0.33, "total_seconds": 23.81}
expiry-mutant
{"stage": "resume", "contents": ["source-1", "source-2", "source-3", "final"], "indexes": [0, 1, 2, 3, 4, 5], "resume_from": 1, "reconnected_replica": "B", "owner_worker": "A", "foreign_resume_http": 404, "replica_processes_distinct": true, "seconds": 0.25}
{"stage": "expired_buffer", "deleted_test_keys": 4, "archived_content": [], "archived_indexes": [5], "events": ["replay", "RunCompleted"], "stored_run_content": "source-1source-2source-3final"}
expiry-restored
{"stage": "resume", "contents": ["source-1", "source-2", "source-3", "final"], "indexes": [0, 1, 2, 3, 4, 5], "resume_from": 1, "reconnected_replica": "B", "owner_worker": "A", "foreign_resume_http": 404, "replica_processes_distinct": true, "seconds": 0.18}
{"stage": "expired_buffer", "deleted_test_keys": 4, "archived_content": ["source-2", "source-3", "final"], "archived_indexes": [2, 3, 4, 5], "events": ["replay", "RunContent", "RunContent", "RunContent", "RunCompleted"], "stored_run_content": "source-1source-2source-3final"}
{"stage": "cancel", "foreign_http": 404, "owner_http": 200, "status": "CANCELLED", "committed_effect_steps": [1], "tail_event_types": ["subscribed", "RunCancelled"], "seconds_to_terminal_and_tail": 0.12, "total_seconds": 20.84}
```

### Reproduction patch
Apply diff below to the full original `stream_probe.py` from [multi-replica report](AGNO-PYDANTIC-MULTI-REPLICA-DEC25.md) (original SHA256 d7ae7d07c093e7a1ee12f5ec53fb26c93dd34dfb654871537039ee6a4abe85fc) to create `stream_expiry_probe.py`. Same local server binary arguments and pinned deps; run normal, add `--plant-skip-content` (must exit 1), restore normal, Ruff. No hosted resources required.
```diff
--- harness-budget-probe/stream_probe.py	2026-12-25 15:36:43.985414902 +0530
+++ harness-budget-probe/stream_expiry_probe.py	2026-12-25 15:38:39.385679269 +0530
@@ -98,7 +98,7 @@
     shared = None if os.environ["PROBE_LOCAL"] == "1" and os.environ["PROBE_REPLICA"] == "B" else os.environ["PROBE_REDIS"]
     service = AgentOS(
         id="probe", db=db, agents=[StreamAgent(id="cloudy",name="Cloudy",db=db,
-                                              store_events=True, events_to_skip=[])],
+                                              store_events=True, events_to_skip=None if os.environ.get('PROBE_SKIP') == '1' else [])],
         authorization=Authorization(verification_keys=[os.environ["PROBE_JWT"]],
                                     algorithm="HS256",verify_audience=True),
         user_isolation=True,
@@ -172,7 +172,8 @@
              "PROBE_REDIS":f"redis://:{redis_password}@127.0.0.1:{redis_port}/0",
              "PROBE_GATE":str(d),"PROBE_JWT":secrets.token_hex(32),
              "AGNO_TELEMETRY":"false","PYDANTIC_AI_NO_BANNER":"1","PYDANTIC_AI_NO_VERSION_CHECK":"1",
-             "PROBE_LOCAL":"1" if "--plant-local-buffer" in sys.argv else "0"}
+             "PROBE_LOCAL":"1" if "--plant-local-buffer" in sys.argv else "0",
+             "PROBE_SKIP":"1" if "--plant-skip-content" in sys.argv else "0"}
         clients={name:httpx.Client(base_url=f"http://127.0.0.1:{p}",trust_env=False,
                                   timeout=httpx.Timeout(12,connect=3)) for name,p in [("A",port_a),("B",port_b)]}
 
@@ -277,6 +278,26 @@
                 assert wait_for(lambda:terminal("B","alice",rid,"resume-case"))["status"]=="COMPLETED"
                 assert effect_rows(rid)==[(1,a.pid),(2,a.pid),(3,a.pid)], "no_duplicate_tool_work"
 
+                # Wait for retained terminal status, then simulate expiry of this run's
+                # Redis event keys only, inside the freshly started disposable Redis.
+                wait_for(lambda: rpc.get(f"agno:os:events:{rid}:status") == b"COMPLETED")
+                keys=list(rpc.scan_iter(match=f"agno:os:events:{rid}:*"))
+                assert keys, "retained_keys_before_expiry"
+                rpc.delete(*keys)
+                assert not list(rpc.scan_iter(match=f"agno:os:events:{rid}:*"))
+                with resume("B","alice",rid,"resume-case",cursor) as after_expiry:
+                    assert after_expiry.status_code==200
+                    archived=list(frames(after_expiry))
+                archive_content=[e["content"] for e in archived if e.get("event")=="RunContent"]
+                archive_indexes=[e["event_index"] for e in archived if "event_index" in e]
+                print(json.dumps({"stage":"expired_buffer","deleted_test_keys":len(keys),
+                                  "archived_content":archive_content,"archived_indexes":archive_indexes,
+                                  "events":[e.get("event") for e in archived],
+                                  "stored_run_content":status("B","alice",rid,"resume-case").get("content")}),flush=True)
+                assert archive_content==["source-2","source-3","final"], "DURABLE_REPLAY_AFTER_BUFFER_EXPIRY"
+                assert archive_indexes==[i for i in indexes if i>cursor], "durable_replay_same_indexes"
+                assert sum(e.get("event")=="RunCompleted" for e in archived)==1, "durable_replay_one_terminal"
+
                 cid,cseen=first("cancel-case")
                 foreign=clients["B"].post(f"/agents/cloudy/runs/{cid}/cancel",headers=headers("bob"),
                                           params={"session_id":"cancel-case"})
```
