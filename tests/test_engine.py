import copy
from datetime import UTC, datetime
from decimal import Decimal

import pytest

from backtesting_engine_from_scratch.boundary import digest, execute


def calculate(sample, policy):
    for record in sample["records"]:
        record["payload_sha256"] = digest(record["payload"])
    return execute(sample, policy, "researcher", now=datetime(2026, 12, 5, 12, tzinfo=UTC))["data"]


def append_record(sample, policy, payload, source_id=None):
    identity = source_id or "extra-" + str(len(sample["records"]))
    at = payload.get("at", "2026-12-01T12:00:00Z")
    record = {
        "source_id": identity,
        "published_at": at,
        "captured_at": at,
        "rights": "synthetic",
        "archived_publication_proven": False,
        "payload_sha256": digest(payload),
        "payload": payload,
    }
    sample["records"].append(record)
    policy["permitted_sources"].append(identity)
    return record


def added(sample, policy, kind, at, **fields):
    seq = max(r["payload"]["sequence"] for r in sample["records"]) + 1
    return append_record(
        sample, policy, dict(kind=kind, event_id="event-" + str(seq), sequence=seq, at=at, **fields)
    )


def test_hand_ledger_fee_income_and_next_bar_timing(sample, policy):
    d = calculate(sample, policy)
    assert Decimal(d["cash"]["USD"]) == Decimal("790.79")
    assert Decimal(d["positions"]["SYNTHETIC"]) == 2
    assert Decimal(d["final_nav"]) == Decimal("1010.79")
    assert Decimal(d["fees_by_currency"]["USD"]) == Decimal(".21")
    assert Decimal(d["income_by_currency"]["USD"]) == 1
    fill = d["fills"][0]
    assert fill["decision_at"] < fill["simulated_fill_at"] < fill["recorded_at"]
    assert Decimal(fill["cash_change"]) == Decimal("-210.21")


def test_replay_and_duplicate_event_no_double_effect(sample, policy):
    baseline = calculate(sample, policy)
    duplicate = copy.deepcopy(sample["records"][3])
    duplicate["source_id"] = "duplicate-bar"
    sample["records"].append(duplicate)
    policy["permitted_sources"].append("duplicate-bar")
    d = calculate(sample, policy)
    assert d["cash"] == baseline["cash"] and d["positions"] == baseline["positions"]
    assert d["state_sha256"] == baseline["state_sha256"]
    assert d["duplicate_events"] == ["event-4"]


def test_first_cashflow_is_not_fake_return(sample, policy):
    sample["records"][0]["payload"] = dict(
        kind="cashflow",
        event_id="event-1",
        sequence=1,
        at="2026-01-01T10:00:00Z",
        currency="USD",
        amount="100.00",
        reason="deposit",
    )
    # Remove all later trading to isolate the independent cashflow oracle.
    sample["records"] = sample["records"][:1]
    d = calculate(sample, policy)
    assert Decimal(d["initial_nav"]) == 1000 and Decimal(d["final_nav"]) == 1100
    assert Decimal(d["pnl_after_external_flows"]) == 0 and Decimal(d["time_weighted_return"]) == 0


def test_partial_fill_uses_prior_known_capacity_and_remaining_quantity(sample, policy):
    sample["records"][1]["payload"]["volume"] = "10"
    d = calculate(sample, policy)
    assert (
        Decimal(d["fills"][0]["quantity"]) == 1 and Decimal(d["orders"]["buy-1"]["remaining"]) == 1
    )
    assert d["orders"]["buy-1"]["status"] == "pending"


def test_cancel_and_expiry_prevent_new_fills(sample, policy):
    sample["records"][2]["payload"]["expires_at"] = "2026-01-02T10:00:00Z"
    d = calculate(sample, policy)
    assert d["fills"] == [] and d["orders"]["buy-1"]["status"] == "expired"
    sample["records"][2]["payload"].pop("expires_at")
    # Replace dividend with an explicit cancellation after the partial fill.
    sample["records"][1]["payload"]["volume"] = "10"
    last = sample["records"][-1]["payload"]
    last.update(kind="cancel", order_id="buy-1")
    for key in ["instrument", "currency", "amount_per_share", "record_at"]:
        last.pop(key)
    d = calculate(sample, policy)
    assert d["orders"]["buy-1"]["status"] == "cancelled" and len(d["fills"]) == 1


def test_split_preserves_value_and_adjusts_holdings(sample, policy):
    added(sample, policy, "split", "2026-01-04T12:00:00Z", instrument="SYNTHETIC", factor="2")
    d = calculate(sample, policy)
    assert Decimal(d["positions"]["SYNTHETIC"]) == 4 and Decimal(
        d["average_cost"]["SYNTHETIC"]
    ) == Decimal("52.5")
    assert Decimal(d["final_nav"]) == Decimal("1010.79")


def test_trusted_risk_halt_is_latched_and_blocks_actions(sample, policy):
    row = added(
        sample,
        policy,
        "risk",
        "2026-01-04T12:00:00Z",
        state="halted",
        valid_until="2026-01-10T00:00:00Z",
    )
    sample["options"]["risk_source_ids"].append(row["source_id"])
    d = calculate(sample, policy)
    assert d["risk_halt_latched"]
    row = added(
        sample,
        policy,
        "risk",
        "2026-01-05T12:00:00Z",
        state="ready",
        valid_until="2026-01-10T00:00:00Z",
    )
    sample["options"]["risk_source_ids"].append(row["source_id"])
    with pytest.raises(ValueError):
        calculate(sample, policy)
    row["payload"]["operator_reset"] = True
    assert not calculate(sample, policy)["risk_halt_latched"]


@pytest.mark.parametrize(
    "change",
    [
        "sequence",
        "future_publication",
        "risk_source",
        "stale_risk",
        "unknown_order",
        "short",
        "cash",
        "lot",
        "currency_precision",
        "conflict",
    ],
)
def test_invalid_or_unauthorized_events_fail_closed(sample, policy, change):
    if change == "sequence":
        sample["records"][2]["payload"]["sequence"] = 99
    elif change == "future_publication":
        sample["records"][0]["published_at"] = "2026-12-01T00:00:00Z"
    elif change == "risk_source":
        sample["options"]["risk_source_ids"] = ["ungranted-risk"]
    elif change == "stale_risk":
        sample["records"][0]["payload"]["valid_until"] = "2026-01-01T11:00:00Z"
    elif change == "unknown_order":
        added(sample, policy, "cancel", "2026-01-04T00:00:00Z", order_id="missing")
    elif change == "short":
        sample["records"][2]["payload"]["side"] = "sell"
    elif change == "cash":
        sample["records"][2]["payload"]["quantity"] = "100"
    elif change == "lot":
        sample["records"][2]["payload"]["quantity"] = "1.5"
    elif change == "currency_precision":
        sample["options"]["initial_cash"]["USD"] = "1000.001"
    elif change == "conflict":
        r = copy.deepcopy(sample["records"][-1])
        r["source_id"] = "conflicting"
        r["payload"]["amount_per_share"] = "99"
        sample["records"].append(r)
        policy["permitted_sources"].append(r["source_id"])
    with pytest.raises(ValueError):
        calculate(sample, policy)


def test_limit_order_respects_limit_and_tick_with_modeled_cost(sample, policy):
    sample["records"][2]["payload"].update(order_type="limit", limit_price="106.00")
    sample["options"]["slippage_bps"] = "10"
    d = calculate(sample, policy)
    assert Decimal(d["fills"][0]["price"]) <= 106 and Decimal(d["fills"][0]["price"]) == Decimal(
        "105.11"
    )


def next_bar(sample, policy, day, op, close, volume="100"):
    return added(
        sample,
        policy,
        "bar",
        f"2026-01-{day:02}T12:00:00Z",
        instrument="SYNTHETIC",
        currency="USD",
        period_start=f"2026-01-{day:02}T11:00:00Z",
        open=str(op),
        high=str(max(op, close)),
        low=str(min(op, close)),
        close=str(close),
        volume=volume,
        tick_size="0.01",
        lot_size="1",
    )


def test_realized_pnl_short_flip_and_close_against_cash_oracle(sample, policy):
    sample["options"]["allow_short"] = True
    added(
        sample,
        policy,
        "order",
        "2026-01-04T13:00:00Z",
        order_id="flip",
        instrument="SYNTHETIC",
        side="sell",
        quantity="3",
        order_type="market",
    )
    next_bar(sample, policy, 5, 120, 115)
    flipped = calculate(sample, policy)
    assert Decimal(flipped["positions"]["SYNTHETIC"]) == -1
    assert Decimal(flipped["cash"]["USD"]) == Decimal("1150.43")
    assert Decimal(flipped["realized_trading_pnl_by_currency"]["USD"]) == 30
    assert Decimal(flipped["average_cost"]["SYNTHETIC"]) == 120
    added(
        sample,
        policy,
        "order",
        "2026-01-06T13:00:00Z",
        order_id="close-short",
        instrument="SYNTHETIC",
        side="buy",
        quantity="1",
        order_type="market",
    )
    next_bar(sample, policy, 7, 110, 105)
    d = calculate(sample, policy)
    assert Decimal(d["cash"]["USD"]) == Decimal("1040.32")
    assert (
        Decimal(d["positions"]["SYNTHETIC"]) == 0 and Decimal(d["average_cost"]["SYNTHETIC"]) == 0
    )
    assert Decimal(d["realized_trading_pnl_by_currency"]["USD"]) == 40


def test_increasing_same_direction_position_updates_average_cost(sample, policy):
    added(
        sample,
        policy,
        "order",
        "2026-01-04T13:00:00Z",
        order_id="add",
        instrument="SYNTHETIC",
        side="buy",
        quantity="1",
        order_type="market",
    )
    next_bar(sample, policy, 5, 120, 125)
    d = calculate(sample, policy)
    assert (
        Decimal(d["positions"]["SYNTHETIC"]) == 3 and Decimal(d["average_cost"]["SYNTHETIC"]) == 110
    )


def test_foreign_cash_conversion_conserves_base_nav_except_declared_rounding(sample, policy):
    sample["options"]["cash_decimal_places"]["EUR"] = 2
    added(sample, policy, "fx", "2026-01-04T12:00:00Z", currency="EUR", base_per_local="1.10")
    added(
        sample,
        policy,
        "conversion",
        "2026-01-04T12:01:00Z",
        from_currency="USD",
        to_currency="EUR",
        from_amount="110.00",
    )
    d = calculate(sample, policy)
    assert Decimal(d["cash"]["EUR"]) == 100 and Decimal(d["cash"]["USD"]) == Decimal("680.79")
    assert Decimal(d["final_nav"]) == Decimal("1010.79")


def test_initial_foreign_valuation_waits_for_explicit_fx(sample, policy):
    sample["records"] = []
    policy["permitted_sources"] = []
    sample["options"].update(
        initial_cash={"EUR": "100.00"}, cash_decimal_places={"USD": 2, "EUR": 2}
    )
    append_record(
        sample,
        policy,
        dict(
            kind="fx",
            event_id="fx1",
            sequence=1,
            at="2026-01-01T00:00:00Z",
            currency="EUR",
            base_per_local="1.10",
        ),
    )
    d = calculate(sample, policy)
    assert Decimal(d["initial_nav"]) == 110 and Decimal(d["final_nav"]) == 110


@pytest.mark.parametrize("change", ["late_capture", "unavailable_capture"])
def test_historical_fill_cannot_use_later_capture_in_system_known(sample, policy, change):
    sample["records"][3]["captured_at"] = "2026-01-03T12:00:00Z"
    with pytest.raises(ValueError):
        calculate(sample, policy)
    sample["knowledge_mode"] = "PUBLIC_HISTORY"
    with pytest.raises(ValueError):
        calculate(sample, policy)
    sample["records"][3]["archived_publication_proven"] = True
    assert calculate(sample, policy)["fills"]


@pytest.mark.parametrize(
    "reason",
    [
        "expired_risk",
        "zero_capacity",
        "latency",
        "limit_not_touched",
        "adverse_price_risk",
        "insufficient_fill_cash",
    ],
)
def test_unfillable_orders_stay_unfilled_without_fabricated_cash_effects(sample, policy, reason):
    if reason == "expired_risk":
        sample["records"][0]["payload"]["valid_until"] = "2026-01-02T11:30:00Z"
    elif reason == "zero_capacity":
        sample["records"][1]["payload"]["volume"] = "0"
    elif reason == "latency":
        sample["options"]["latency_seconds"] = 86400
    elif reason == "limit_not_touched":
        sample["records"][2]["payload"].update(order_type="limit", limit_price="90")
    else:
        sample["records"][3]["payload"].update(open="1000", high="1000", low="1000", close="1000")
        if reason == "insufficient_fill_cash":
            sample["options"]["max_gross_leverage"] = "5"
    d = calculate(sample, policy)
    assert d["fills"] == [] and Decimal(d["cash"]["USD"]) == 1000


@pytest.mark.parametrize(
    "change",
    [
        "overlap",
        "tick_change",
        "bad_tick",
        "fractional_split",
        "unfunded_withdrawal",
        "unknown_split",
        "base_fx",
        "unknown_precision",
    ],
)
def test_unit_calendar_and_settlement_ambiguities_fail_closed(sample, policy, change):
    if change == "overlap":
        sample["records"][3]["payload"]["period_start"] = "2026-01-01T11:00:00Z"
    elif change == "tick_change":
        sample["records"][3]["payload"]["tick_size"] = "0.1"
    elif change == "bad_tick":
        sample["records"][1]["payload"]["open"] = "100.001"
    elif change == "fractional_split":
        added(
            sample, policy, "split", "2026-01-04T00:00:00Z", instrument="SYNTHETIC", factor="1.25"
        )
    elif change == "unfunded_withdrawal":
        added(
            sample,
            policy,
            "cashflow",
            "2026-01-04T00:00:00Z",
            currency="USD",
            amount="-900.00",
            reason="withdrawal",
        )
    elif change == "unknown_split":
        added(sample, policy, "split", "2026-01-04T00:00:00Z", instrument="UNKNOWN", factor="2")
    elif change == "base_fx":
        added(sample, policy, "fx", "2026-01-04T00:00:00Z", currency="USD", base_per_local="2")
    else:
        added(
            sample,
            policy,
            "cashflow",
            "2026-01-04T00:00:00Z",
            currency="EUR",
            amount="100",
            reason="deposit",
        )
    with pytest.raises(ValueError):
        calculate(sample, policy)
