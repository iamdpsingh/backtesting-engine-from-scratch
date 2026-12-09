# Backtesting Engine from Scratch

Build an independently usable deterministic event-driven simulation engine with its core execution and accounting logic implemented from scratch.

**Independent standalone product** `QSP-01`. Repository: [backtesting-engine-from-scratch](https://github.com/iamdpsingh/backtesting-engine-from-scratch). Implementation status: **IN PROGRESS**. An independently runnable offline domain engine, strict library/CLI contracts, original financial reference tests and private research workspace are implemented. Full standalone acceptance remains open.

## Scope and independent use

Own the event queue/clock, order lifecycle, explicit fill model, portfolio ledger, costs/actions and deterministic replay. Do not wrap Backtrader, Zipline, vectorbt or another engine and label it from scratch. General-purpose parsing/storage/scientific/test libraries may be reused with attribution; core simulation and accounting remain project-owned.

The product owns its source, data/model/run manifests, configuration, tests, releases and private state. It must be usable without ArthaVenture or another platform checkout. Other applications may consume explicitly versioned outputs or opt-in interfaces. Reuse targets do not own the product name or define its scope.

## Inputs and outputs

Inputs: Immutable point-in-time price/corporate-action/event tapes; historical universe and calendar snapshots; versioned strategy specifications; initial cash/positions; fees, spread, slippage, fill/latency and financing conventions; clock/seed and source-rights manifest.

Outputs: Replayable event/order/fill/cash/position traces, reconciled exact-decimal ledgers, strategy/benchmark equity curves, drawdown/turnover/cost metrics, assumption/coverage warnings and reproducible run artifacts.

## Engineering and implementation plan

Read [project plan](docs/PROJECT_PLAN.md), [proposed contracts](docs/CONTRACTS.md), [roadmap](docs/ROADMAP.md), [agent instructions](AGENTS.md), [contribution protocol](CONTRIBUTING.md) and [security boundaries](SECURITY.md). Shared details and component mappings live in [financial-platform-context](https://github.com/iamdpsingh/financial-platform-context).

The Python library, CLI, JSON schemas and locked environment are adopted for local offline research. Live provider, empirical production/model qualification and deployment remain open. The full advanced scope remains required; a thin demo or wrapper does not close standalone acceptance.

## Documentation checks

```sh
python3 tools/validate_docs.py
git diff --check
```

## Next implementation task

Exchange calendars, financing/borrow, delisting and historical-universe qualification; durable mid-tape checkpoints; broader order types and licensed provider integration.

## Owner and license

Maintained by **Dhruv Pratap Singh**. [GitHub](https://github.com/iamdpsingh) · [LinkedIn](https://in.linkedin.com/in/dhruvpratapsingh30) · [Portfolio](https://iamdpsingh.vercel.app/). [MIT License](LICENSE) covers original code/documentation; third-party data/models/libraries retain their own terms.

## Run independently

```sh
uv sync --locked --python 3.12
uv run --locked backtesting-engine-from-scratch run --file examples/request.json --policy examples/policy.json --principal researcher --format markdown
```

Deterministic event-tape simulation; exact-decimal cash, position, fee, dividend and FX ledgers; next-bar partial fills, cancel/expiry, splits, short closing, limits and independently configured risk freshness/halt controls. Scientific model estimates declare limitations; passing mechanics is not evidence of investment returns. Examples are original synthetic software fixtures. See [runtime contracts](docs/RUNTIME.md).

## Durable private runs

Formal platform component **92**; alias QSP-01. [Workspace guide](docs/WORKSPACE.md) covers private run history, actor-bound idempotency, integrity verification, retention/purge and signed backup/restore. [Current acceptance and remaining work](docs/FINTECH_ACCEPTANCE.md) distinguishes passing local checks from full-product qualification.

## Resume immutable replays

[Save a signed checkpoint and resume in a new process](docs/CHECKPOINTS.md).
