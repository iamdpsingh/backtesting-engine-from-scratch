# Backtesting Engine from Scratch - independent domain/workflow implementation

State: IN PROGRESS. Formal component ID 92; stable alias QSP-01. User requires full standalone fintech product, not setup-only or thin component wrapper. No pushes today.

Read AGENTS/README/full project plan/contracts and actual related original source before implementing. The canonical domain/application implementation belongs here; no developer absolute imports, shared writable databases or imported backtesting framework. Implement the README's first task and full required domain behavior incrementally; keep all unmet product/evaluation/operations requirements explicit.

Adopt scoped fintech-request-v1/policy-v1/result-v1 JSON/SDK/CLI interfaces: strict finite bounded payloads, exact decimal strings, explicit sources/rights/publication/capture/cutoff, separate host-trusted policy and identity, input/output hashes and independent expected-value/error checks. Reuse the already inspected generic stateless MDP boundary as MIT-owned infrastructure, not as domain capability. Core algorithms below are independent project implementations and need their own numerical/accounting oracle tests.

Deliver independent install/package/CLI/report, versioned schemas, original deterministic fixtures, source/code/config hashes, domain/precision/error/permission/temporal tests, declarations of statistical/model assumptions and operations/recovery where stateful. Do not claim provider, model/strategy quality or production scale without real evidence. Raw provider capture, richer interfaces, calibration and all broader acceptance gates remain mandatory and tracked; software core completion is not full product completion.

Files: src/, tests/, examples/, schemas/, pyproject/uv lock, runtime CI, current README/contracts/roadmap/status/evidence. Checks: locked Ruff/pytest >=90%, schema/real CLI, independent reference cases, package build and declared supported Python versions. Keep failed checks. Record tested source or file digests; no external publication before tomorrow.
