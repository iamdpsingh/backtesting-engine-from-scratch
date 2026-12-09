# Resume a backtest from a private checkpoint

A checkpoint freezes a prefix of an immutable tape. The engine saves cash, position and average cost, marks and FX, pending orders in FIFO order, fills, risk state, return and drawdown state, history used by corporate actions, event receipts and the next cursor. Resuming processes only the suffix. Outputs include the uninterrupted ledger and trace, duplicate-event receipts, and the same output hash.

Use a new directory and create a dedicated local signing key once:

```sh
mkdir -m 700 checkpoint-demo
uv run --locked python -m backtesting_engine_from_scratch.checkpoint --key checkpoint-demo/key init-key
uv run --locked python -m backtesting_engine_from_scratch.checkpoint --key checkpoint-demo/key save --file examples/request.json --policy examples/policy.json --principal researcher --after 3 --checkpoint checkpoint-demo/snapshot.json
uv run --locked python -m backtesting_engine_from_scratch.checkpoint --key checkpoint-demo/key resume --file examples/request.json --policy examples/policy.json --principal researcher --checkpoint checkpoint-demo/snapshot.json
```

The ordinal counts admitted records, including duplicates. For the synthetic example the key and checkpoint are private files and the resulting NAV is USD 1010.79. To restart after an interruption, run resume in a new process with the same inputs. Compare `output_sha256` to the ordinary run. The checkpoint CLI returns data, warnings and output hash.

The signature binds the saved state to the admitted tape, options, UTC cutoff, knowledge mode, principal, policy and implementation files. Revalidation happens before the checkpoint state is decoded. The policy is still required at resume. If policy, tape or code changes, start a fresh run from the beginning. Existing complete-run receipts and workspace backups retain their independent formats.

Checkpoint and key creation publish complete files atomically and refuse overwrites. Use a local filesystem that supports hard links. Keep the private key alongside your protected operator configuration and away from untrusted processes. Save the exact input, policy and code revision separately. The checkpoint includes financial data and is signed but unencrypted. Retain only as long as your data rights allow. A key loss or failed signature requires replay from the original input. The implementation assumes an operator-controlled host and does not guarantee anti-rollback or crash durability after sudden power loss.

Run `uv run --locked pytest tests/test_checkpoint.py` to compare every cut of an immutable tape containing duplicate events and partial fills, resume in a fresh process, and test rejection of tampering, key replacement and access changes.
