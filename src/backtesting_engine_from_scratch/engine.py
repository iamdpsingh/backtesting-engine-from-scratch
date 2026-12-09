"""Project-owned deterministic event simulation, exact-decimal cash and position accounting.

No backtesting framework is imported. A bar fill is a declared research model, not a venue receipt.
"""

from __future__ import annotations

from decimal import ROUND_CEILING, ROUND_FLOOR, ROUND_HALF_EVEN, Decimal
from typing import Annotated, Literal

from pydantic import Field, TypeAdapter, model_validator

from .boundary import (
    Currency,
    Identifier,
    Model,
    Money,
    Nonnegative,
    Positive,
    Probability,
    Timestamp,
    digest,
)

PROJECT_ID = "QSP-01"


class Event(Model):
    event_id: Identifier
    sequence: Annotated[int, Field(ge=1, le=1000000)]
    at: Timestamp


class FX(Event):
    kind: Literal["fx"]
    currency: Currency
    base_per_local: Positive


class Risk(Event):
    kind: Literal["risk"]
    state: Literal["ready", "stale", "halted"]
    valid_until: Timestamp
    operator_reset: bool = False


class Bar(Event):
    kind: Literal["bar"]
    instrument: Identifier
    currency: Currency
    period_start: Timestamp
    open: Positive
    high: Positive
    low: Positive
    close: Positive
    volume: Nonnegative
    tick_size: Positive
    lot_size: Positive

    @model_validator(mode="after")
    def prices(self):
        if (
            self.period_start >= self.at
            or self.low > min(self.open, self.close)
            or self.high < max(self.open, self.close)
        ):
            raise ValueError("Invalid bar time/OHLC bounds")
        if any(p % self.tick_size for p in [self.open, self.high, self.low, self.close]):
            raise ValueError("Bar price violates tick size")
        return self


class Order(Event):
    kind: Literal["order"]
    order_id: Identifier
    instrument: Identifier
    side: Literal["buy", "sell"]
    quantity: Positive
    order_type: Literal["market", "limit"]
    limit_price: Positive | None = None
    expires_at: Timestamp | None = None

    @model_validator(mode="after")
    def semantics(self):
        if (self.order_type == "limit") != (self.limit_price is not None):
            raise ValueError("Explicit matching market/limit fields required")
        if self.expires_at is not None and self.expires_at <= self.at:
            raise ValueError("Order expires before admission")
        return self


class Cancel(Event):
    kind: Literal["cancel"]
    order_id: Identifier


class Flow(Event):
    kind: Literal["cashflow"]
    currency: Currency
    amount: Money
    reason: Identifier


class Conversion(Event):
    kind: Literal["conversion"]
    from_currency: Currency
    to_currency: Currency
    from_amount: Positive


class Dividend(Event):
    kind: Literal["dividend"]
    instrument: Identifier
    currency: Currency
    amount_per_share: Nonnegative
    record_at: Timestamp


class Split(Event):
    kind: Literal["split"]
    instrument: Identifier
    factor: Positive


Payload = Annotated[
    FX | Risk | Bar | Order | Cancel | Flow | Conversion | Dividend | Split,
    Field(discriminator="kind"),
]
ADAPTER = TypeAdapter(Payload)


class Options(Model):
    base_currency: Currency
    initial_cash: Annotated[dict[Currency, Nonnegative], Field(min_length=1, max_length=20)]
    cash_decimal_places: Annotated[dict[Currency, int], Field(min_length=1, max_length=20)]
    fee_bps: Annotated[Nonnegative, Field(le=100)]
    spread_bps: Annotated[Nonnegative, Field(le=100)]
    slippage_bps: Annotated[Nonnegative, Field(le=100)]
    max_volume_participation: Annotated[Probability, Field(gt=0)] = Decimal("0.1")
    max_gross_leverage: Annotated[Positive, Field(le=5)] = Decimal("1")
    max_mark_age_seconds: Annotated[int, Field(ge=0, le=86400 * 31)] = 86400 * 7
    latency_seconds: Annotated[int, Field(ge=0, le=86400 * 7)] = 0
    allow_short: bool = False
    allow_margin: bool = False
    risk_source_ids: Annotated[list[Identifier], Field(min_length=1, max_length=100)]

    @model_validator(mode="after")
    def conventions(self):
        if not set(self.initial_cash) <= set(self.cash_decimal_places) or any(
            type(v) is not int or not 0 <= v <= 8 for v in self.cash_decimal_places.values()
        ):
            raise ValueError("Every cash currency needs declared decimal places 0-8")
        if len(self.risk_source_ids) != len(set(self.risk_source_ids)):
            raise ValueError("Risk source IDs must be unique host configuration")
        for c, v in self.initial_cash.items():
            if v.quantize(Decimal(1).scaleb(-self.cash_decimal_places[c])) != v:
                raise ValueError("Initial cash exceeds declared currency precision")
        return self


def payload_schema():
    return ADAPTER.json_schema()


def analyze(records, raw_options, as_of, *, knowledge_mode="SYSTEM_KNOWN"):
    return _replay(records, raw_options, as_of, knowledge_mode=knowledge_mode)


def _replay(records, raw_options, as_of, *, knowledge_mode, resume=None, stop_after=None):
    options = Options.model_validate(raw_options)
    if (
        len(records) > 2000
        or sum(r.payload.get("kind") == "order" for r in records)
        * sum(r.payload.get("kind") == "bar" for r in records)
        > 50000
    ):
        raise ValueError("Event tape work budget exceeded")
    if resume is None:
        cash = dict(options.initial_cash)
        positions = {}
        averages = {}
        marks = {}
        fx = {options.base_currency: (Decimal(1), None)}
        orders = {}
        fills = []
        receipts = {}
        trace = []
        duplicates = []
        position_history = []
        last_sequence = 0
        last_at = None
        risk = None
        halted = False
        external_flows = Decimal(0)
        initial_nav = None
        previous_nav = None
        index = Decimal(1)
        peak = Decimal(1)
        worst = Decimal(0)
        fees_by_currency = {}
        realized_by_currency = {}
        income_by_currency = {}
        offset = 0
    else:
        offset, ledger = resume
        cash = ledger["cash"]
        positions = ledger["positions"]
        averages = ledger["averages"]
        marks = ledger["marks"]
        fx = ledger["fx"]
        orders = ledger["orders"]
        fills = ledger["fills"]
        receipts = ledger["receipts"]
        trace = ledger["trace"]
        duplicates = ledger["duplicates"]
        position_history = ledger["position_history"]
        last_sequence = ledger["last_sequence"]
        last_at = ledger["last_at"]
        risk = ledger["risk"]
        halted = ledger["halted"]
        external_flows = ledger["external_flows"]
        initial_nav = ledger["initial_nav"]
        previous_nav = ledger["previous_nav"]
        index = ledger["index"]
        peak = ledger["peak"]
        worst = ledger["worst"]
        fees_by_currency = ledger["fees_by_currency"]
        realized_by_currency = ledger["realized_by_currency"]
        income_by_currency = ledger["income_by_currency"]

    def saved():
        return {
            "cash": cash,
            "positions": positions,
            "averages": averages,
            "marks": marks,
            "fx": fx,
            "orders": orders,
            "fills": fills,
            "receipts": receipts,
            "trace": trace,
            "duplicates": duplicates,
            "position_history": position_history,
            "last_sequence": last_sequence,
            "last_at": last_at,
            "risk": risk,
            "halted": halted,
            "external_flows": external_flows,
            "initial_nav": initial_nav,
            "previous_nav": previous_nav,
            "index": index,
            "peak": peak,
            "worst": worst,
            "fees_by_currency": fees_by_currency,
            "realized_by_currency": realized_by_currency,
            "income_by_currency": income_by_currency,
        }

    def quantize(value, currency):
        if currency not in options.cash_decimal_places:
            raise ValueError("Unknown currency precision")
        return value.quantize(
            Decimal(1).scaleb(-options.cash_decimal_places[currency]), rounding=ROUND_HALF_EVEN
        )

    def fx_rate(currency, at, strict=False):
        if currency not in fx:
            raise ValueError("Missing FX rate")
        rate, time = fx[currency]
        if (
            strict
            and time is not None
            and (at - time).total_seconds() > options.max_mark_age_seconds
        ):
            raise ValueError("Stale FX rate")
        return rate

    def nav(at, strict=False):
        total = sum((value * fx_rate(c, at, strict) for c, value in cash.items()), Decimal(0))
        for asset, qty in positions.items():
            if qty == 0:
                continue
            if asset not in marks:
                raise ValueError("Unpriced position")
            m = marks[asset]
            if strict and (at - m["at"]).total_seconds() > options.max_mark_age_seconds:
                raise ValueError("Stale position mark")
            total += qty * m["price"] * fx_rate(m["currency"], at, strict)
        return total

    def ready(at):
        return (
            risk is not None
            and risk.state == "ready"
            and not halted
            and risk.at <= at <= risk.valid_until
        )

    def check_projected(asset, signed_qty, at, pending=True):
        current = nav(at, True)
        if current <= 0:
            raise ValueError("Nonpositive NAV blocks admission")
        quantities = dict(positions)
        if pending:
            for state in orders.values():
                if state["status"] == "pending":
                    quantities[state["instrument"]] = quantities.get(
                        state["instrument"], Decimal(0)
                    ) + state["remaining"] * (1 if state["side"] == "buy" else -1)
        quantities[asset] = quantities.get(asset, Decimal(0)) + signed_qty
        if not options.allow_short and any(q < 0 for q in quantities.values()):
            raise ValueError("Short position not permitted")
        gross = Decimal(0)
        for name, qty in quantities.items():
            m = marks[name]
            gross += abs(qty * m["price"] * fx_rate(m["currency"], at, True))
        if gross > current * options.max_gross_leverage:
            raise ValueError("Independent gross exposure limit exceeded")

    def snapshot(at, event_id, flow=Decimal(0)):
        nonlocal initial_nav, previous_nav, index, peak, worst
        try:
            value = nav(at)
        except ValueError:
            trace.append(
                {"event_id": event_id, "at": at, "nav": None, "state": "unpriced_fx_or_positions"}
            )
            return
        if initial_nav is None:
            if value <= 0:
                raise ValueError("Positive starting NAV required")
            initial_nav = value
            previous_nav = value
        else:
            denominator = previous_nav + flow
            if denominator <= 0:
                raise ValueError("External flow invalidates performance denominator")
            index *= value / denominator
        peak = max(peak, index)
        dd = index / peak - 1
        worst = min(worst, dd)
        previous_nav = value
        trace.append(
            {
                "event_id": event_id,
                "at": at,
                "nav": value,
                "cash": dict(cash),
                "positions": dict(positions),
                "performance_index": index,
                "drawdown": dd,
            }
        )

    for number, source in enumerate(records[offset:], offset + 1):
        event = ADAPTER.validate_python(source.payload)
        fingerprint = digest(source.payload)
        if event.event_id in receipts:
            if receipts[event.event_id] != fingerprint:
                raise ValueError("Conflicting repeated event ID")
            duplicates.append(event.event_id)
            if number == stop_after:
                return saved()
            continue
        if event.sequence != last_sequence + 1 or last_at is not None and event.at < last_at:
            raise ValueError("New event tape requires contiguous sequence and causal timestamps")
        if source.published_at > event.at or event.at > as_of:
            raise ValueError("Event unavailable at its processing clock")
        if source.captured_at > event.at and (
            knowledge_mode != "PUBLIC_HISTORY" or not source.archived_publication_proven
        ):
            raise ValueError("Late capture requires explicit reconstructed public-history evidence")
        receipts[event.event_id] = fingerprint
        last_sequence = event.sequence
        last_at = event.at
        flow = Decimal(0)
        if initial_nav is None and last_sequence == 1:
            try:
                starting = nav(event.at)
            except ValueError:
                starting = None
            if starting is not None:
                if starting <= 0:
                    raise ValueError("Positive starting NAV required")
                initial_nav = previous_nav = starting
        if isinstance(event, FX):
            if event.currency == options.base_currency and event.base_per_local != 1:
                raise ValueError("Base FX must be one")
            fx[event.currency] = (event.base_per_local, event.at)
        elif isinstance(event, Risk):
            if source.source_id not in options.risk_source_ids or event.valid_until < event.at:
                raise ValueError("Untrusted or invalid risk state")
            if halted and event.state == "ready" and not event.operator_reset:
                raise ValueError("Latched halt requires explicit trusted operator reset")
            if event.state == "halted":
                halted = True
            elif event.state == "ready" and event.operator_reset:
                halted = False
            risk = event
        elif isinstance(event, Flow):
            if initial_nav is None:
                raise ValueError("Resolve starting FX valuation before cashflows")
            if quantize(event.amount, event.currency) != event.amount:
                raise ValueError("Cashflow precision violation")
            cash[event.currency] = cash.get(event.currency, Decimal(0)) + event.amount
            if not options.allow_margin and cash[event.currency] < 0:
                raise ValueError("Cash withdrawal exceeds balance")
            flow = event.amount * fx_rate(event.currency, event.at, True)
            external_flows += flow
        elif isinstance(event, Conversion):
            if event.from_currency == event.to_currency or not ready(event.at):
                raise ValueError("Invalid or risk-blocked FX conversion")
            if quantize(event.from_amount, event.from_currency) != event.from_amount:
                raise ValueError("FX debit precision violation")
            if (
                not options.allow_margin
                and cash.get(event.from_currency, Decimal(0)) < event.from_amount
            ):
                raise ValueError("Insufficient FX debit cash")
            credit = quantize(
                event.from_amount
                * fx_rate(event.from_currency, event.at, True)
                / fx_rate(event.to_currency, event.at, True),
                event.to_currency,
            )
            cash[event.from_currency] = (
                cash.get(event.from_currency, Decimal(0)) - event.from_amount
            )
            cash[event.to_currency] = cash.get(event.to_currency, Decimal(0)) + credit
        elif isinstance(event, Cancel):
            if event.order_id not in orders:
                raise ValueError("Unknown order cancellation")
            state = orders[event.order_id]
            if state["status"] == "pending":
                state["status"] = "cancelled"
        elif isinstance(event, Order):
            if not ready(event.at):
                raise ValueError("Independent risk state blocks new order")
            if event.order_id in orders:
                raise ValueError("Duplicate order business ID")
            if event.instrument not in marks:
                raise ValueError("Order requires prior eligible market mark")
            m = marks[event.instrument]
            if (event.at - m["at"]).total_seconds() > options.max_mark_age_seconds:
                raise ValueError("Stale order mark")
            if (
                event.quantity % m["lot"]
                or event.limit_price is not None
                and event.limit_price % m["tick"]
            ):
                raise ValueError("Order tick/lot mismatch")
            signed = event.quantity * (1 if event.side == "buy" else -1)
            check_projected(event.instrument, signed, event.at)
            if event.side == "buy" and not options.allow_margin:
                reserved = sum(
                    (
                        s["remaining"]
                        * (
                            s["limit_price"]
                            if s["limit_price"] is not None
                            else marks[s["instrument"]]["price"]
                        )
                        * (1 + options.fee_bps / 10000)
                        for s in orders.values()
                        if s["status"] == "pending"
                        and s["side"] == "buy"
                        and marks[s["instrument"]]["currency"] == m["currency"]
                    ),
                    Decimal(0),
                )
                estimated = (
                    (event.limit_price if event.limit_price is not None else m["price"])
                    * event.quantity
                    * (1 + options.fee_bps / 10000)
                )
                if reserved + estimated > cash.get(m["currency"], Decimal(0)):
                    raise ValueError("Insufficient unreserved order cash")
            orders[event.order_id] = {
                "instrument": event.instrument,
                "side": event.side,
                "quantity": event.quantity,
                "remaining": event.quantity,
                "order_type": event.order_type,
                "limit_price": event.limit_price,
                "admitted_at": event.at,
                "sequence": event.sequence,
                "expires_at": event.expires_at,
                "status": "pending",
            }
        elif isinstance(event, Bar):
            previous = marks.get(event.instrument)
            if previous is not None and (
                previous["currency"],
                previous["tick"],
                previous["lot"],
            ) != (event.currency, event.tick_size, event.lot_size):
                raise ValueError("Instrument convention changed without migration")
            if previous is not None and event.period_start < previous["at"]:
                raise ValueError("Overlapping market bars")
            capacity = (
                Decimal(0)
                if previous is None
                else min(previous["volume"], event.volume) * options.max_volume_participation
            )
            capacity = (capacity / event.lot_size).to_integral_value(
                rounding=ROUND_FLOOR
            ) * event.lot_size
            # Model fill uses a prior admitted decision and prior-known liquidity cap.
            marks[event.instrument] = {
                "price": event.open,
                "currency": event.currency,
                "at": event.period_start,
                "tick": event.tick_size,
                "lot": event.lot_size,
                "volume": event.volume,
            }
            for order_id, state in sorted(orders.items(), key=lambda pair: pair[1]["sequence"]):
                if state["status"] != "pending" or state["instrument"] != event.instrument:
                    continue
                if state["expires_at"] is not None and state["expires_at"] <= event.at:
                    state["status"] = "expired"
                    continue
                if (
                    not ready(event.period_start)
                    or risk.valid_until < event.at
                    or (event.period_start - state["admitted_at"]).total_seconds()
                    <= options.latency_seconds
                ):
                    continue
                if capacity <= 0:
                    continue
                buy = state["side"] == "buy"
                limit = state["limit_price"]
                if limit is not None and (event.low > limit if buy else event.high < limit):
                    continue
                raw_price = (
                    event.open
                    if limit is None
                    else min(event.open, limit)
                    if buy
                    else max(event.open, limit)
                )
                impact = (options.spread_bps / 2 + options.slippage_bps) / 10000
                price = raw_price * (1 + impact if buy else 1 - impact)
                price = (price / event.tick_size).to_integral_value(
                    rounding=ROUND_CEILING if buy else ROUND_FLOOR
                ) * event.tick_size
                if price <= 0 or limit is not None and (price > limit if buy else price < limit):
                    continue
                quantity = min(state["remaining"], capacity)
                signed = quantity * (1 if buy else -1)
                try:
                    check_projected(event.instrument, signed, event.period_start, pending=False)
                except ValueError:
                    continue
                fee = quantize(price * quantity * options.fee_bps / 10000, event.currency)
                change = -signed * price - fee
                if quantize(change, event.currency) != change:
                    raise ValueError(
                        "Trade cash violates declared currency precision; choose compatible ticks/lots"
                    )
                if not options.allow_margin and cash.get(event.currency, Decimal(0)) + change < 0:
                    continue
                old = positions.get(event.instrument, Decimal(0))
                avg = averages.get(event.instrument, Decimal(0))
                new = old + signed
                realized = Decimal(0)
                if old == 0 or old * signed > 0:
                    avg = (abs(old) * avg + abs(signed) * price) / abs(new)
                else:
                    closed = min(abs(old), abs(signed))
                    realized = closed * (price - avg) * (1 if old > 0 else -1)
                    if new == 0:
                        avg = Decimal(0)
                    elif old * new < 0:
                        avg = price
                cash[event.currency] = cash.get(event.currency, Decimal(0)) + change
                positions[event.instrument] = new
                averages[event.instrument] = avg
                fees_by_currency[event.currency] = (
                    fees_by_currency.get(event.currency, Decimal(0)) + fee
                )
                realized_by_currency[event.currency] = (
                    realized_by_currency.get(event.currency, Decimal(0)) + realized
                )
                state["remaining"] -= quantity
                capacity -= quantity
                if state["remaining"] == 0:
                    state["status"] = "filled"
                fills.append(
                    {
                        "fill_id": event.event_id + ":" + order_id,
                        "order_id": order_id,
                        "instrument": event.instrument,
                        "side": state["side"],
                        "quantity": quantity,
                        "price": price,
                        "fee": fee,
                        "currency": event.currency,
                        "decision_at": state["admitted_at"],
                        "simulated_fill_at": event.period_start if limit is None else event.at,
                        "recorded_at": event.at,
                        "source_id": source.source_id,
                        "cash_change": change,
                        "realized_trading_pnl": realized,
                    }
                )
            marks[event.instrument] = {
                "price": event.close,
                "currency": event.currency,
                "at": event.at,
                "tick": event.tick_size,
                "lot": event.lot_size,
                "volume": event.volume,
            }
        elif isinstance(event, Dividend):
            if (
                event.record_at > event.at
                or event.instrument not in marks
                or marks[event.instrument]["currency"] != event.currency
            ):
                raise ValueError("Invalid dividend record/currency convention")
            qty = Decimal(0)
            for at, asset, value in position_history:
                if asset == event.instrument and at <= event.record_at:
                    qty = value
            amount = quantize(qty * event.amount_per_share, event.currency)
            cash[event.currency] = cash.get(event.currency, Decimal(0)) + amount
            income_by_currency[event.currency] = (
                income_by_currency.get(event.currency, Decimal(0)) + amount
            )
        else:
            if event.instrument not in marks:
                raise ValueError("Unknown split instrument")
            m = marks[event.instrument]
            quantity = positions.get(event.instrument, Decimal(0)) * event.factor
            if quantity % m["lot"]:
                raise ValueError("Split needs explicit fractional-share/cash-in-lieu convention")
            positions[event.instrument] = quantity
            averages[event.instrument] = averages.get(event.instrument, Decimal(0)) / event.factor
            m["price"] /= event.factor
            m["volume"] *= event.factor
            for state in orders.values():
                if state["instrument"] == event.instrument and state["status"] == "pending":
                    state["remaining"] *= event.factor
                    state["quantity"] *= event.factor
                    if state["remaining"] % m["lot"]:
                        raise ValueError("Split pending-order lot mismatch")
                    if state["limit_price"] is not None:
                        state["limit_price"] /= event.factor
                        if state["limit_price"] % m["tick"]:
                            raise ValueError("Split pending limit needs explicit tick migration")
        for asset, qty in positions.items():
            position_history.append((event.at, asset, qty))
        snapshot(event.at, event.event_id, flow)
        if number == stop_after:
            return saved()
    if initial_nav is None:
        raise ValueError("No complete starting valuation")
    final = nav(last_at)
    state = {
        "cash": cash,
        "positions": positions,
        "average_cost": averages,
        "last_sequence": last_sequence,
        "last_event_at": last_at,
        "final_nav": final,
    }
    return {
        "base_currency": options.base_currency,
        "initial_nav": initial_nav,
        "final_nav": final,
        "external_flows_base": external_flows,
        "pnl_after_external_flows": final - initial_nav - external_flows,
        "time_weighted_return": index - 1,
        "worst_drawdown": worst,
        "cash": cash,
        "positions": positions,
        "average_cost": averages,
        "fees_by_currency": fees_by_currency,
        "realized_trading_pnl_by_currency": realized_by_currency,
        "income_by_currency": income_by_currency,
        "orders": orders,
        "fills": fills,
        "event_trace": trace,
        "duplicate_events": duplicates,
        "risk_halt_latched": halted,
        "state_sha256": digest(state),
        "tape_payload_sha256": digest([r.payload for r in records]),
        "processed_unique_events": last_sequence,
        "cash_rounding": "declared currency decimal places; HALF_EVEN; no implicit fractional trade cash",
        "fill_model": "next eligible bar open; prior-known liquidity cap; OHLC limit-touch model; chronological FIFO",
    }, [
        "Offline simulation only. Intrabar paths/queue priority and real executions are not reconstructed from OHLC bars.",
        "Data/rights/risk-source/clock assertions trust local configuration; no simulated result grants live authority.",
        "FX conversion rounding, fees and cashflows are explicit; interest/borrow/tax and fractional-share settlement require separate supported contracts.",
    ]
