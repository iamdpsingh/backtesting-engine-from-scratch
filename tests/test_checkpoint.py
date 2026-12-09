import copy
import json
import subprocess
import sys
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

import pytest

from backtesting_engine_from_scratch.boundary import digest, execute
from backtesting_engine_from_scratch.checkpoint import create, resume

NOW = datetime(2026, 12, 6, tzinfo=UTC)
KEY = bytes(range(32))


def test_round_trip_at_every_unique_and_duplicate_record(sample, policy):
    duplicate = copy.deepcopy(sample["records"][2])
    duplicate["source_id"] = "duplicate-order"
    sample["records"].insert(3, duplicate)
    policy["permitted_sources"].append(duplicate["source_id"])
    sample["records"][1]["payload"]["volume"] = "10"
    sample["records"][1]["payload_sha256"] = digest(sample["records"][1]["payload"])
    expected = execute(sample, policy, "researcher", now=NOW)
    assert len(expected["data"]["fills"]) == 1
    assert expected["data"]["orders"]["buy-1"]["status"] == "pending"
    for offset in range(1, len(sample["records"])):
        saved = create(sample, policy, "researcher", key=KEY, after=offset, now=NOW)
        actual = resume(
            sample,
            policy,
            "researcher",
            json.loads(json.dumps(saved, sort_keys=True)),
            key=KEY,
            now=NOW,
        )
        assert actual == {k: expected[k] for k in ["data", "warnings", "output_sha256"]}


def test_reject_modified_state_policy_tape_or_key(sample, policy):
    original = create(sample, policy, "researcher", key=KEY, after=2, now=NOW)
    changed = {**original, "offset": 3}
    for checkpoint, key in [(changed, KEY), (original, b"x" * 32)]:
        with pytest.raises(ValueError, match="signature"):
            resume(sample, policy, "researcher", checkpoint, key=key, now=NOW)
    altered = copy.deepcopy(policy)
    altered["permitted_sources"].pop()
    with pytest.raises(ValueError, match="does not match"):
        resume(sample, altered, "researcher", original, key=KEY, now=NOW)
    changed_tape = copy.deepcopy(sample)
    changed_tape["records"][1]["payload"]["volume"] = "10"
    changed_tape["records"][1]["payload_sha256"] = digest(changed_tape["records"][1]["payload"])
    with pytest.raises(ValueError, match="does not match"):
        resume(changed_tape, policy, "researcher", original, key=KEY, now=NOW)
    with pytest.raises(ValueError, match="Permission"):
        resume(sample, policy, "visitor", original, key=KEY, now=NOW)


def test_cli_restarts_in_a_new_process_and_preserves_old_checkpoint(tmp_path):
    root = Path(__file__).resolve().parents[1]
    key = tmp_path / "key"
    saved = tmp_path / "snapshot"
    prefix = [sys.executable, "-m", "backtesting_engine_from_scratch.checkpoint", "--key", str(key)]
    common = [
        "--file",
        str(root / "examples/request.json"),
        "--policy",
        str(root / "examples/policy.json"),
        "--principal",
        "researcher",
        "--checkpoint",
        str(saved),
    ]
    subprocess.run([*prefix, "init-key"], check=True)
    subprocess.run([*prefix, "save", *common, "--after", "3"], check=True)
    before = saved.read_bytes()
    assert saved.stat().st_mode & 0o077 == 0 and key.stat().st_mode & 0o077 == 0
    assert (
        subprocess.run([*prefix, "save", *common, "--after", "2"], capture_output=True).returncode
        == 2
    )
    assert saved.read_bytes() == before
    result = json.loads(subprocess.check_output([*prefix, "resume", *common]))
    assert Decimal(result["data"]["final_nav"]) == Decimal("1010.79")


def test_cli_key_rotation_and_tamper_fail_without_printing_state(tmp_path, monkeypatch, capsys):
    from backtesting_engine_from_scratch import checkpoint as cli

    root = Path(__file__).resolve().parents[1]
    key = tmp_path / "private.key"
    saved = tmp_path / "private.json"

    def call(action, *extra):
        prefix = ["checkpoint", "--key", str(key), action]
        if action != "init-key":
            prefix += [
                "--file",
                str(root / "examples/request.json"),
                "--policy",
                str(root / "examples/policy.json"),
                "--principal",
                "researcher",
                "--checkpoint",
                str(saved),
            ]
        monkeypatch.setattr(sys, "argv", prefix + list(extra))
        return cli.main()

    assert call("init-key") == 0
    assert call("save", "--after", "0") == 2
    assert not saved.exists()
    assert call("save", "--after", "4") == 0
    assert call("resume") == 0
    assert json.loads(capsys.readouterr().out)["data"]["processed_unique_events"] == 5
    key.chmod(0o644)
    assert call("resume") == 2
    key.chmod(0o600)
    key.write_bytes(b"x" * 32)
    assert call("resume") == 2
    assert capsys.readouterr().out == ""
