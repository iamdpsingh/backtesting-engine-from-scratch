# Backtesting Engine from Scratch

Build an independently usable deterministic event-driven simulation engine with its core execution and accounting logic implemented from scratch.

**Independent standalone product** `QSP-01`. Repository: [backtesting-engine-from-scratch](https://github.com/iamdpsingh/backtesting-engine-from-scratch). Implementation status: **NOT STARTED**; this initial repository contains the project specification and documentation checks, not a runnable finance engine or a passing financial/model evaluation.

## Scope and independent use

Own the event queue/clock, order lifecycle, explicit fill model, portfolio ledger, costs/actions and deterministic replay. Do not wrap Backtrader, Zipline, vectorbt or another engine and label it from scratch. General-purpose parsing/storage/scientific/test libraries may be reused with attribution; core simulation and accounting remain project-owned.

The product owns its source, data/model/run manifests, configuration, tests, releases and private state. It must be usable without ArthaVenture or another platform checkout. Other applications may consume explicitly versioned outputs or opt-in interfaces. Reuse targets do not own the product name or define its scope.

## Inputs and outputs

Inputs: Immutable point-in-time price/corporate-action/event tapes; historical universe and calendar snapshots; versioned strategy specifications; initial cash/positions; fees, spread, slippage, fill/latency and financing conventions; clock/seed and source-rights manifest.

Outputs: Replayable event/order/fill/cash/position traces, reconciled exact-decimal ledgers, strategy/benchmark equity curves, drawdown/turnover/cost metrics, assumption/coverage warnings and reproducible run artifacts.

## Engineering and implementation plan

Read [project plan](docs/PROJECT_PLAN.md), [proposed contracts](docs/CONTRACTS.md), [roadmap](docs/ROADMAP.md), [agent instructions](AGENTS.md), [contribution protocol](CONTRIBUTING.md) and [security boundaries](SECURITY.md). Shared details and component mappings live in [financial-platform-context](https://github.com/iamdpsingh/financial-platform-context).

No runtime SDK/API, dependency lock, provider, model artifact, benchmark, live trade or production deployment is claimed. Choose and test implementation technology in a bounded implementation task. The full advanced scope remains required; a thin demo or wrapper does not close standalone acceptance.

## Documentation checks

```sh
python3 tools/validate_docs.py
git diff --check
```

## Next implementation task

Implement a deterministic event queue and one-instrument exact-decimal ledger with an independent reference oracle and temporal/order/fee/cancel tests.

## Owner and license

Maintained by **Dhruv Pratap Singh**. [GitHub](https://github.com/iamdpsingh) · [LinkedIn](https://in.linkedin.com/in/dhruvpratapsingh30) · [Portfolio](https://iamdpsingh.vercel.app/). [MIT License](LICENSE) covers original code/documentation; third-party data/models/libraries retain their own terms.
