"""Signed private checkpoints for an immutable, admitted simulation tape."""

import argparse
import hashlib
import hmac
import json
import os
import secrets
import sys
import tempfile
from datetime import UTC, datetime
from decimal import Context, Decimal, localcontext
from pathlib import Path

from . import boundary, engine

LIMIT = 16_000_000
SCHEMA = "backtest-checkpoint-v1"
DOMAIN = b"backtest-checkpoint-v1\x00"


def implementation_hash():
    return boundary.digest(
        [
            hashlib.sha256(Path(module.__file__).read_bytes()).hexdigest()
            for module in (boundary, engine, sys.modules[__name__])
        ]
    )


def pack(value):
    # Order maps retain insertion order, which is part of FIFO execution.
    if isinstance(value, dict):
        return ["map", [[key, pack(item)] for key, item in value.items()]]
    if isinstance(value, (tuple, list)):
        return ["array", [pack(item) for item in value]]
    if isinstance(value, Decimal):
        return ["decimal", str(value)]
    if isinstance(value, datetime):
        return ["utc", boundary.serial(value)]
    if isinstance(value, engine.Risk):
        return ["risk", boundary.serial(value)]
    if value is None or type(value) in (str, bool, int):
        return ["scalar", value]
    raise ValueError("Unsupported ledger state type")


def unpack(node):
    tag, value = node
    if tag == "map":
        return {key: unpack(item) for key, item in value}
    if tag == "array":
        return [unpack(item) for item in value]
    if tag == "decimal":
        return Decimal(value)
    if tag == "utc":
        return boundary.utc(value)
    if tag == "risk":
        return engine.Risk.model_validate(value)
    if tag == "scalar":
        return value
    raise ValueError("Unsupported checkpoint state")


def signature(body, key):
    if not isinstance(key, bytes) or len(key) != 32:
        raise ValueError("Use a private 32-byte checkpoint key")
    payload = boundary.canonical(body).encode()
    if len(payload) > LIMIT - 128:
        raise ValueError("Checkpoint exceeds byte limit")
    return hmac.new(key, DOMAIN + payload, "sha256").hexdigest()


def eligible(raw, policy_raw, principal, now):
    request = boundary.Request.model_validate(raw)
    policy = boundary.Policy.model_validate(policy_raw)
    clock = now or datetime.now(UTC)
    if clock.tzinfo is None or clock.utcoffset().total_seconds() or request.as_of > clock:
        raise ValueError("UTC clock required")
    records = boundary.admitted(request, policy, principal, clock)
    identity = boundary.digest(
        [
            request.dataset_id,
            request.as_of,
            request.knowledge_mode,
            request.options,
            policy_raw,
            principal,
            implementation_hash(),
            records,
        ]
    )
    return request, records, identity


def create(raw, policy_raw, principal, *, key, after, now=None):
    request, records, identity = eligible(raw, policy_raw, principal, now)
    if type(after) is not int or not 0 < after < len(records):
        raise ValueError("Checkpoint must end before the last admitted record")
    with localcontext(Context(prec=180)):
        state = engine._replay(
            records,
            request.options,
            request.as_of,
            knowledge_mode=request.knowledge_mode,
            stop_after=after,
        )
    body = {
        "schema_version": SCHEMA,
        "input_binding": identity,
        "offset": after,
        "state": pack(state),
    }
    return {**body, "signature": signature(body, key)}


def resume(raw, policy_raw, principal, checkpoint, *, key, now=None):
    request, records, identity = eligible(raw, policy_raw, principal, now)
    if not isinstance(checkpoint, dict) or set(checkpoint) != {
        "schema_version",
        "input_binding",
        "offset",
        "state",
        "signature",
    }:
        raise ValueError("Invalid checkpoint shape")
    body = {name: value for name, value in checkpoint.items() if name != "signature"}
    claimed = checkpoint["signature"]
    if not isinstance(claimed, str) or not hmac.compare_digest(signature(body, key), claimed):
        raise ValueError("Checkpoint signature mismatch")
    if body["schema_version"] != SCHEMA or body["input_binding"] != identity:
        raise ValueError("Checkpoint does not match the admitted tape, policy or engine")
    offset = body["offset"]
    if type(offset) is not int or not 0 < offset < len(records):
        raise ValueError("Invalid checkpoint offset")
    with localcontext(Context(prec=180)):
        data, warnings = engine._replay(
            records,
            request.options,
            request.as_of,
            knowledge_mode=request.knowledge_mode,
            resume=(offset, unpack(body["state"])),
        )
    result = boundary.serial(
        {"data": data, "warnings": warnings, "output_sha256": boundary.digest(data)}
    )
    if len(boundary.canonical(result).encode()) > 8_000_000:
        raise ValueError("Output byte limit exceeded")
    return result


def write_new(path, payload):
    # Publish the complete file atomically. A collision preserves the old file.
    with tempfile.NamedTemporaryFile(dir=path.parent) as stage:
        stage.write(payload)
        stage.flush()
        os.fsync(stage.fileno())
        os.link(stage.name, path)


def read_private(path, limit):
    if path.is_symlink() or not path.is_file() or path.stat().st_mode & 0o077:
        raise ValueError("Private regular file required")
    with path.open("rb") as handle:
        raw = handle.read(limit + 1)
    if len(raw) > limit:
        raise ValueError("Private file exceeds byte limit")
    return raw


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--key", type=Path, required=True)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("init-key")
    for action in ("save", "resume"):
        mode = sub.add_parser(action)
        mode.add_argument("--file", required=True)
        mode.add_argument("--policy", required=True)
        mode.add_argument("--principal", required=True)
        mode.add_argument("--checkpoint", type=Path, required=True)
        if action == "save":
            mode.add_argument("--after", type=int, required=True)
    args = parser.parse_args()
    try:
        if args.command == "init-key":
            write_new(args.key, secrets.token_bytes(32))
            return 0
        raw = boundary.read_json(args.file)
        policy = boundary.read_json(args.policy)
        key = read_private(args.key, 32)
        if args.command == "save":
            saved = create(raw, policy, args.principal, key=key, after=args.after)
            write_new(args.checkpoint, boundary.canonical(saved).encode())
        else:
            saved = json.loads(
                read_private(args.checkpoint, LIMIT), object_pairs_hook=boundary.no_duplicates
            )
            print(boundary.canonical(resume(raw, policy, args.principal, saved, key=key)))
        return 0
    except (ValueError, OSError, TypeError, KeyError, ArithmeticError, RecursionError):
        print(
            "Checkpoint operation rejected. Check the inputs, policy, key and engine revision.",
            file=sys.stderr,
        )
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
