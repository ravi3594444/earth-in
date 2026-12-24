# Cloudy production specification v1.0 — review draft
**2026-12-24** · Earth-in / Cloudy · design before application implementation
Status: proposed design + verified pre-build tests. No production code, deployment, external outreach or main merge authorized by this package. The product owner must accept the specification and separately approve deployment. Build only deliberate tests and isolated prototypes until review.

## Reading order
1. [Product requirements](01-PRD.md): problem, users, scope, journeys, measurable acceptance.
2. [System architecture](02-ARCHITECTURE.md): runtime boundaries, scheduling, concurrency, memory, failure recovery.
3. [Data contracts](03-DATA-CONTRACTS.md): schema entities and versioning, evidence and claims.
4. [API and events](04-API-EVENTS.md): command, SSE, progress, cancellation, idempotency.
5. [Scientific specification](05-SCIENCE.md): data admission, geometry, radiometry, weather, validation.
6. [UX and agent behavior](06-UX-AGENT.md): frontend states, tools, natural conversations, consent.
7. [Security, operations and infrastructure](07-SECURITY-OPS.md): isolation, secrets, quotas, SLOs, deployment.
8. [Quality gates and acceptance tests](08-TEST-PLAN.md): positive/negative, fault injection, mutation checks, live and scientific evidence.
9. [Engineering handoff](09-HANDOFF.md): milestones, files, dependency/ownership boundaries and release sequence.
10. [Test evidence](10-VERIFIED-TESTS.md): run results and open blockers. Reproducible scripts and logs in proof archive.
11. [Owner-approved quality rules](11-QUALITY-RULES.md) and [example test receipt](test-receipt.example.json).
12. [Requirements traceability](requirements-matrix.csv): requirements → acceptance tests → status.

## Prior canonical research
- [Production architecture v2](../2026-12-23/architecture-v2.md) and [34-page production research](../2026-12-23/production-research-report.pdf)
- [106-entry catalog](../2026-12-23/capability-catalog-design.json) (records, not all working tools)
- [Roadmap video's detailed engineering plan](../2026-12-23/cloudy-production-roadmap.md)
- [Scientific validation plan](../2026-12-23/scientific-validation-plan-v1.md) and [decision](../2026-12-23/cloudy-scientific-pilot-decision-dec24.md)
- [All earlier reproducible proofs](../2026-12-23/README.md#reproducible-evidence-packs)

This package supersedes the implementation *ordering* in the earlier roadmap, not the source measurements. If contradictions arise, data/claim admission and user privacy take precedence. No production readiness claim. A new model/harness is an optional dependency behind an adapter, not a reason to redesign the product.

## Independent review follow-up

[Seven review gaps, tested and dispositioned](12-REVIEW-ADDENDUM.md) · [reproducible follow-up proof](cloudy-review-gap-proof-dec24.zip). Equal timestamps fixed in pinned ADK; two-sided writes/FK/reset and extra numerical/CI mutants tested. NOCA remains research-only outside P0; no production changes.

## Latest decisions and harness design (Dec 24, 17:50 IST)
Read [DECISIONS.md](DECISIONS.md) before changing implementation. It records
owner direction, especially the legacy Vercel 210-second cap being **not** a
Cloudy research lifetime. [RUNTIME-RELIABILITY.md](RUNTIME-RELIABILITY.md)
adds the proposed durable task policy, anti-loop/recovery, context and
test/evaluation plan. Codex implements; Bul reviews. No managed DB, migration,
main merge or production deployment authorized by these documents.

### Evening verification
[HARNESS-FAULT-REVIEW-DEC24.md](HARNESS-FAULT-REVIEW-DEC24.md) documents
the verified legacy loop and pinned nested ADK cap contract with test
receipts and new H01–H07 acceptance cases. Application branch is unchanged.
