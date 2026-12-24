# Database and data contract specification
Draft contracts; no DDL applied yet. Versions independent of UI and model. JSON Schema generated and validated from Pydantic models with extra fields forbidden, enums/finite numeric constraints and explicit nullable unknown. Each schema has stable ID and version, additive migration only within compatible minor versions; breaking changes new major and read adapter. Authorizer resolves tenant/user from verified session not model arguments. Use UUIDs, timestamptz UTC, IANA timezone separately; decimals/units explicit, nullable values not zero.

| Entity | Essential fields / constraints |
|---|---|
| tenant / member | tenant_id, user_id, role, consent/version; unique membership; delete/export policies |
| conversation | tenant_id, conversation_id, owner_user_id, type main/subchat, parent_id, title, created/updated, version; one active main per user |
| message | tenant/conversation ids, message_id, role, content/artifact refs, order, client_request_id, created, reply_to; unique (conversation, client_request_id) scoped by author |
| farm / area_version | tenant_id/area_id/version_id, user-confirmed geometry (GeoJSON WGS84 normalized polygon/multipolygon/radius/region), geometry digest, area_m2, precision, boundary source/consent, created/updated, replaced_by; immutable versions |
| farm_event | id, area_version, kind crop/sowing_window/growth_stage/irrigation/harvest/fertilizer/pest/photo, reported_at, observed time or range, source=user_reported/sensor/verified_external, value+unit, uncertainty, artifact ref, season, revision, consent |
| memory | tenant,user, scope conversation/area/season/preference, fact type, value, evidence/log ref, confidence and provenance, expires_at/valid interval, revision, deleted_at; manual edit/delete |
| run | tenant,user,conversation,run_id, kind chat/research/watch, client idempotency key, request digest, status, created/deadline, area_version nullable, model config revision, budget/version, terminal result id, cancel flag |
| attempt/lease | run_id, attempt_id, worker lane, lease epoch, expiry, heartbeat, retry reason, start/end; unique active attempt per run; CAS fence every terminal/side-effect commit |
| checkpoint | tenant,run,checkpoint_seq, schema_version, immutable constraints, previous evidence/child IDs, work plan/next step, budget and deadline, last_event_seq, fences, pending dependency/input; no credentials |
| operation_call | operation_id, normalized params digest, area_version, source version, run/attempt, reserved/actual usage, idempotency key/provider_request_id, status, uncertainty/reconcile, error code |
| source_descriptor / operation_registry | dataset/version, geography/time/support, class availability, license eligibility, auth requirement flag only, adapter/schema revision, input/output types, freshness policy, budget, disabled reason/health |
| evidence_receipt | immutable evidence_id, tenant or authorized public cache ref, run/area version, source/asset/revision/hash, retrieved_at, available_at proof nullable, observed interval/issued_at/valid interval, analysis area native CRS/grid/effective resolution, QA/calibration, units and metric, usable numerator/denominator, uncertainty, license, artifact refs, eligibility/status and rejection reason |
| claim | claim_id, kind observation/comparison/forecast/context/hypothesis/user_reported, metric identifier, receipt IDs, exact scope+interval, canonical value/unit and disclaimers derived by server, comparison support rule, validation status, renderer revision |
| artifact | owner/scope, storage key (not public URL), media type/length/hash, source/license, retention/expiry, ACL, report references |
| run_event | tenant/run/seq, event_id, type, safe payload, schema_version, committed_at; unique seq and event_id; terminal event exactly once |
| watch/outbox | owner/area/version/criteria/cadence/quiet hours, last checked/last finding hash, lock/fence, next due, idempotent dispatch state/receipt, disabled flag |
| approval/input | run,pending_id, exact operation/digest or question, requested_at, deadline, status, response and actor; authorize exact proposed scope, stale replies rejected |
| audit | tenant, action code, actor/role, run/operation ids, timestamp/status, redacted counts; no prompt/credential/precise geometry in shared telemetry |

All tenant data joins use composite (tenant_id, id) FKs and indexed access; public source blocks may be shared but tenant-derived AOI subsets/receipts/reports must remain scoped. PostgreSQL FORCE RLS on all app owned tenant tables, nonowner service roles, no BYPASSRLS, SET LOCAL tenant context in transaction; explicit authorization for application roles. Separate migrations/DDL privileged role, ADK internal schema isolated from client SQL, user IDs must be namespace-derived, application service ACL checked before calling ADK. Test absent/malformed tenant context fails closed and pool reuse/rollback never leaks. Local actual PostgreSQL/ADK independent process and RLS reference proofs passed; actual production schema and worker integration remain to implement and test.

## Evidence receipt example (illustrative schema)
```json
{
  "version": "earth-evidence.v1",
  "evidence_id": "opaque-server-id",
  "area_version_id": "opaque-server-id",
  "source": {"dataset": "sentinel-2-l2a", "asset_id": "scene-id", "revision": "exact-revision", "sha256": "digest", "license_class": "commercial_ok"},
  "temporal": {"observed_at": "2026-12-17T04:53:43Z", "available_at": null, "retrieved_at": "2026-12-24T06:00:00Z", "issued_at": null, "valid_from": null, "valid_to": null},
  "spatial": {"scope": "field", "native_spacing_m": [10,10], "effective_resolution_m": null, "output_spacing_m": [10,10], "usable_cells": 0, "total_cells": 7, "fully_contained_cells": 0, "coverage_fraction": 0.0},
  "calibration": {"status": "calibrated_reflectance", "method": "tier-specific", "offset": null, "scale": null},
  "metric": {"name": "mean_ndvi", "value": null, "unit": "1"},
  "quality": {"status": "insufficient_evidence", "reason": "no_usable_native_support", "freshness": "dated_observation"}
}
```
Illustration only, not actual field receipt. Reject historical use if available_at unknown and request needs strict-as-of. Do not admit value when unsupported. Model may propose evidence references, operation params and claim types; server validates/derives all numbers, units, dates and scope. Separate scientific target/status from prose. Artifacts can be cited only from authorized immutable receipts, not provider URL guesses.
