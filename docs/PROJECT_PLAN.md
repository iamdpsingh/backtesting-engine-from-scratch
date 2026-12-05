# QSP-01 - Backtesting Engine from Scratch

Status: CONFIRMED project direction, 2026-12-05. Implementation: IN_PROGRESS; see RUNTIME.md and FINTECH_ACCEPTANCE.md for the adopted scope. Detailed algorithms, deployment and interfaces below are requirements/proposals to adopt through authorized implementation, not evidence that they exist.

## Purpose and full standalone behavior

Build an independently usable deterministic event-driven simulation engine with its core execution and accounting logic implemented from scratch.

Own the event queue/clock, order lifecycle, explicit fill model, portfolio ledger, costs/actions and deterministic replay. Do not wrap Backtrader, Zipline, vectorbt or another engine and label it from scratch. General-purpose parsing/storage/scientific/test libraries may be reused with attribution; core simulation and accounting remain project-owned.

## Inputs

Immutable point-in-time price/corporate-action/event tapes; historical universe and calendar snapshots; versioned strategy specifications; initial cash/positions; fees, spread, slippage, fill/latency and financing conventions; clock/seed and source-rights manifest.

## Outputs and ownership

Replayable event/order/fill/cash/position traces, reconciled exact-decimal ledgers, strategy/benchmark equity curves, drawdown/turnover/cost metrics, assumption/coverage warnings and reproducible run artifacts.

Own the project's state and release lifecycle here. Related original component responsibilities: 47, 61, 49, 51, 50. These mappings are reuse opportunities and traceability, not verified runtime dependencies. Inspect actual source pins/exports/tests before choosing reuse/adapt/extend/refactor/replace. New independent capability must satisfy this project's scope; existing upstream limitations are tracked gaps. Maintain neutral identities and optional consumer adapters; do not duplicate or mutate another project's canonical ledger/model registry without an adopted ownership/migration decision.

## Failure and control behavior

Future observations, same-bar causal violations, duplicate/conflicting events or fills, unpriced/delisted holdings, missing calendar/action mappings, stale risk state, invalid ticks/lots/FX and interrupted replay must reject or produce explicit unavailable/partial states. Research execution is simulation only.

Money uses exact decimal strings across boundaries or explicitly contracted integer ticks/minor units internally. Scientific calculations declare independent reference tolerances and rounding/error behavior. Preserve aware UTC event/publication/capture/effective/revision times and explicit exchange/display zones. Apply authorization, data rights and cutoff filtering before retrieval, calculations, caches and model context. No unknown permission/integrity/stale-risk state grants action authority. Default to offline research/simulation; actual live activity requires separate operator authorization and qualification.

## Observable acceptance

1. Independently calculate a small multi-fill cash/position/fee ledger; enforce conservation after partial fills, cancels, splits, dividends, shorts and multi-currency conversions under declared rules.
2. Replay one immutable tape twice and across a checkpoint/restart; event and ledger hashes match and no fill/cash effect posts twice.
3. A feature using future data, an order filled before its admitted decision time and a survivorship-biased historical universe fail explicit gates.
4. Compare a held-out strategy with simple baselines using causal splits, realistic costs and all trial records; passing mechanics does not certify alpha.

Also require independent installation/use, an appropriate usable research/report surface, versioned schemas and compatibility/migration fixtures, reproducible environment/data/code/model manifests, original offline fixtures and deterministic clocks, functional/failure/permission/temporal/recovery tests, predeclared empirical qualification where applicable, and measured workload-specific performance/cost limits. Security, privacy, rights, retention, observability, backup/restore and release/rollback procedures require real evidence before production readiness.

## First bounded task

Implement a deterministic event queue and one-instrument exact-decimal ledger with an independent reference oracle and temporal/order/fee/cancel tests.

Read the relevant central source/card/contracts and inspect actual examples/tests. Write inputs, outputs, files, assumptions, failure semantics, independent acceptance cases, source SHA and exact check commands before implementing. Record evidence, preserve failed candidates/checks and leave one next actionable task. Do not invent test counts or reduce full scope to this first task.
