# Product requirements document — Cloudy v1
## Purpose and customer
An always-available, conversational personal assistant for farmers that understands a saved farm or area, obtains qualified Earth data and presents traceable observations with useful context. Initial controlled pilot: Bihar/eastern India, user-confirmed Rabi wheat and other crops. Global place/region support remains the long-term architecture; coverage is capability-specific, not a promise of every operation everywhere. Farmers are free users; B2B report, compliance and lending workflows are separate later products with independent validation, licensing and product approval.

**Problem:** smallholders have many disparate weather, imagery and advisory resources, but no clear answer about what the data actually supports for their farm. The current prototype is a fixed Purnea report and is not a reliable personal conversational service. A report with citations alone may still be wrong. Success is a useful answer with scope, date, uncertainty, and follow-up even when data is absent, not a compelling false diagnosis.

## Personas / core journeys
- Farmer with intermittent mobile internet: open Cloudy, ask normal question in preferred language, select or confirm farm geometry as needed, receive short answer. If no usable image, show last dated observation and local weather/farm logs, never silently switch to neighboring field.
- Farmer with a photo/symptom: attach photo with consent, associate with area/version and timestamp, ask what to check; Cloudy describes visible features/uncertainty, asks missing crop/phenology/mgmt info, retrieves qualified public advice, never claims a verified diagnosis without evidence.
- Returning farmer: one ongoing main chat and optional explicit sub-chats for problems/farms; remembers confirmed preferences and seasonal farm events, shows evidence activity, can edit/delete memory/logs; old season not applied automatically.
- Research request: long-running task keeps running after closing app; shows actual milestones (resolving area, searching data, verifying dates, working, report ready), allows input, cancel, resume; ordinary chat still works while research waits.
- Admin/operator: inspect run summary, source/operation health, redacted traces/cost/retries, disable broken capabilities; no access to private farm data by default and no silent use of demo evidence.

## Functional requirements
P01 Ordinary chat must not require satellite data or a farm boundary; distinguish simple conversation vs data request vs durable research without rigid canned routing.
P02 Geocode place, use map to draw/confirm GeoJSON boundary, record immutable area version and user-owned farm. Region or city allowed. Geometry changes do not mutate old report.
P03 Farmer can confirm crop, sowing date/window or unknown, crop stage, management and log irrigation/harvest/pest/fertilizer/watering notes and photo. Logs marked user-reported, not independently verified measurements. Never require all fields to chat.
P04 Read verified current/historical weather, surface vegetation observation, water candidates, modeled soil and regional atmospheric layers via narrow tools. Only eligible capabilities requested; catalog not fully loaded. Provide data availability and age; no weather forecast fabricated by model.
P05 Research public papers/advisories through validated sources, document timestamps and scope; metadata-only search results not treated as study conclusions. Browser on demand in a bounded isolated job.
P06 Each measurement, change, and forecast must have evidence provenance; report only allowed claims, deterministic numeric formatting. Distinguish regional context, evidence, possible explanations, user reports, and guidance. Claim gate applies to PDFs/notifications as well as chat.
P07 Durable event history, cancellable/interruptible/resumable jobs, child tasks, clarification and saved artifacts. No duplicate effect on retry or stale worker completion. User may open secondary chats intentionally.
P08 Personal memory scopes: user preferences, verified farm facts and seasonal reports; private and editable/deletable, confirmation where uncertain. No cross-user memory or leakage of exact farm coordinates.
P09 Watch user-authorized area/events using scheduled data refresh, no LLM while idle. Notify only meaningful changes presently supported; no automatic risky intervention or outreach.
P10 Production UX: minimal white/mint layout, responsive desktop/mobile, collapsible side panels, small map expands for geometry, natural chat, true progress, clear loading/error/empty state and keyboard/accessibility. Existing React components/style library retained.
P11 Export structured evidence JSON and human report, version/checksum, cite source and timestamp. Never expose internal secrets or raw private records through signed public links.

## Non-goals / release limits
No claim of field-level stress/disease/harvest/yield prediction, exact fertilizer requirement, bug species from satellite, confirmed flood solely from optical water, autonomous irrigation/drone actuation, insurance or EUDR legal certification. Do not charge users or build billing now. No general-purpose device agent in Cloudy; browser specialist reads public sources. No unbounded web crawl, Google imagery scientific analysis, superresolution scientific pixels, noncommercial GEE/Open-Meteo in commercial core. No assumed user data shared outside product.

## Pilot outcome criteria (targets, not measured)
- At least 30 curated multi-turn conversation cases with a balance of positive and adversarial questions, including Hindi/English, no crop/date, fog, narrow plots, wrong-area and no-data. All critical scope/claim/security checks pass; content usability evaluated by independent reviewers and permitted pilot users.
- No critical unsupported numeric/cause claims, wrong-tenant evidence, unacknowledged duplicate actions or silent fixture substitution in release suite; negative examples actively fail mutated implementations.
- Durable ACK target p95 <1s and genuine initial status <2s on warm pilot path, benchmarked with 10 simultaneous active users and 2 heavy workers (actual capacity not yet proven). Ordinary chat should not wait for 94s report. Measured p95 and error rate drive capacity, no arbitrary claim of speed.
- Worker/network interruption exercise: 100 reconnect/idempotency trials, no missing/duplicated terminal outcome, no cross-user events, correct restoration.
- Scientific output is observation-only and has appropriate independent method/evidence validation. Prediction requires a separate acceptance programme.
