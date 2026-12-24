# HTTP API / SSE / status contract
All endpoints under /v1, versioned JSON, authenticated. Owner subject/tenant from session, not body. Commands return quickly, transactions insert commands/runs/events together. Use HTTPS; same-origin auth or short-lived authorized backend connection, no query-string permanent credentials. CORS narrow, CSRF for cookie mutations. Public health returns only safe readiness; no provider config or PII.

| Method/path | Body / behavior | Response |
|---|---|---|
| POST /conversations | type main/subchat,parent optional | 201 or existing main |
| GET /conversations/{id}/messages?after=seq | scoped list, pagination | 200 |
| POST /conversations/{id}/messages | client_message_id, text, attachments, optional area_version_id | 202 {message_id,run_id,status,event_cursor}; same idempotency key+digest returns same run; conflicting digest 409 |
| POST /runs | explicit research with user goal, scope, requested context | 202 {run_id,status,event_cursor} |
| GET /runs/{id} | safe state, error summary/partial/result refs | 200 |
| GET /runs/{id}/events?after=N | SSE with event ID seq, Last-Event-ID support; replay > N, ordered | 200 text/event-stream; 404 unauthorized or nonexistent; 410 cursor compacted with snapshot metadata |
| POST /runs/{id}/input | pending_id, response, idempotency_key | 202, stale or already different response 409 |
| POST /runs/{id}/cancel | client key | 202 cancel_requested; effective final via event |
| POST /areas | source + geometry type, precision etc | 201 immutable version |
| POST /areas/{id}/versions | exact prior version + new geometry | 201 or stale 409 |
| POST /farm-events | area_version, kind, observed time/date range, user-reported value | 201; editable revision rather than silent mutation |
| GET/PATCH/DELETE /memory/{id} | user edit/remove scopes | 200/204; deletion revokes derivative access according to retention policy |
| POST /watches, PATCH/DELETE /watches/{id} | cadence/conditions/consent and cancellation | 201/200/204 |
| GET /artifacts/{id} | authorized one-time short-lived fetch or streaming | 200; no public default |
| GET /catalog?query=... | bounded metadata, route availability and scope | 200; no secrets |

Validation errors 422, unauthorized 401, permission/scope denial 403/404, quota 429 with retry-after, provider unavailable 503, no usable evidence is successful truthful partial response where safe, not a false HTTP 500 or substitute fixture. Error response includes code, user-safe message, retryable, correlation ID; never raw stack/key/secret. HTTP 202 only acknowledges accepted work, not outcome; no 200 with unsupported factual claim.

## Event format
```json
{
  "schema": "cloudy-event.v1",
  "run_id": "r123",
  "seq": 8,
  "type": "evidence.available",
  "at": "2026-12-24T06:00:00Z",
  "data": {"evidence_id":"e123","kind":"observation","scope":"region","status":"available"}
}
```
SSE id: 8, event: evidence.available, data: JSON. Reconnect resumes from durable cursor. UI deduplicates by run_id+seq, supports gap/backfill and terminal event. Client must not infer success from stream ending. SSE heartbeat comments (no durable sequence) on idle. Committed progress only, safe limited event payloads. Text deltas may be streamed for ordinary chat; scientific claims only become final after validation. Do not expose raw chain-of-thought, provider credentials, private trace or an unvalidated research conclusion as progress.

Event types: run.accepted, run.queued, run.started, stage.changed, tool.started, tool.completed, tool.failed, evidence.available, evidence.rejected, child.started, child.completed, input.required, input.received, run.waiting, run.resumed, answer.delta (non-claim ordinary text), artifact.ready, run.partial, run.succeeded, run.failed, run.cancel_requested, run.cancelled. Terminal exactly once. Link stage and operation IDs; durations/retries masked, don't show fake percent. Claim/evidence list available on status endpoint via sanitized refs. Audit/store event first, then notification.
