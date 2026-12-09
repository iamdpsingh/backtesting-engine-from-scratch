# Adopted offline runtime v1

Deterministic event-tape simulation; exact-decimal cash, position, fee, dividend and FX ledgers; next-bar partial fills, cancel/expiry, splits, short closing, limits and independently configured risk freshness/halt controls.

Python >=3.12,<3.15; Pydantic strict typed validation; project-owned domain calculations, no finance-engine wrapper. Install with `uv sync --locked`. The public Python boundary is `backtesting_engine_from_scratch.boundary.execute(raw_request, raw_policy, principal, now=aware_utc_clock)`; deterministic `now` injection is for tests/trusted callers. CLI uses the real UTC clock, never a supplied historical capture clock.

Request/policy/result schemas are `fintech-request-v1`, `fintech-policy-v1`, `fintech-result-v1` in schemas/. Domain payload/options schemas are exported separately. `schema --kind request|result|policy|payload|options` prints actual schemas. Examples/MANIFEST.json labels original synthetic data and hashes; source publication/capture, rights, payload integrity and as-of filters precede domain parsing. Unknown versions/fields/ambiguous units fail. JSON duplicates/nonfinite numbers and CLI input above 2 MB fail. Monetary and exact accounting transport uses decimal strings; scientific pricing/statistical calculations use explicitly scoped tolerances and methods in source/tests. UTC offsets are required.

`run --format markdown` is a usable local research report; default JSON is intended for versioned optional consumers. Every result carries source IDs, input/policy/data hashes, engine version, generated/as-of/knowledge-mode metadata and assumptions/warnings. A raw historical snapshot reconstructed after event time must be labeled PUBLIC_HISTORY with publication evidence, never fabricated as a contemporaneously captured observation. Source hashes establish integrity, not the truth or license of the observations.

[Private workspaces](WORKSPACE.md) add durable actor-bound receipts, retention, recovery and export without changing stateless contracts. Stateless calls cannot enforce cross-run experimental blindness.

## Required next scope

Exchange calendars, financing/borrow, delisting and historical-universe qualification; independently qualify the checkpoint workflow on broader tapes; broader order types and licensed provider integration.

The full project plan is not reduced to this release. No external licensed/live data, strategy profitability, live execution, production service or complete model/domain coverage is claimed. Related platform IDs are reuse opportunities until actual typed producer/consumer fixtures and source pins are verified.

[Signed restart checkpoints](CHECKPOINTS.md) are available for the local replay engine.
