from __future__ import annotations

import json
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest

from crypto_trader.corporate_actions import (
    CorporateActionCatalogue,
    CorporateActionCatalogueError,
    CorporateActionCoverage,
    CorporateActionDiagnostics,
    CorporateActionEvent,
    CorporateActionWindowRejected,
    instrument_identity,
)
from crypto_trader.foundation import Instrument

BASE = datetime(2026, 1, 1, tzinfo=UTC)
SOURCE = "https://www.binance.com/en/support/announcement/detail/test-corporate-action"


def selected_instrument(
    *,
    exchange_id: str = "binance",
    market_type: str = "crypto",
    product_type: str = "spot",
    symbol: str = "BTEST/USDT",
) -> Instrument:
    base, quote = symbol.split("/", maxsplit=1)
    return Instrument(
        exchange_id=exchange_id,
        market_type=market_type,
        product_type=product_type,
        symbol=symbol,
        base_asset=base,
        quote_asset=quote,
    )


def complete_coverage(
    instrument: Instrument,
    *,
    start: datetime = BASE - timedelta(days=30),
    end: datetime = BASE + timedelta(days=30),
    complete: bool = True,
    retrieved_at: datetime = BASE,
    verified_at: datetime = BASE,
    valid_until: datetime = BASE + timedelta(days=365),
) -> CorporateActionCoverage:
    return CorporateActionCoverage(
        exchange_id=instrument.exchange_id,
        market_type=instrument.market_type,
        product_type=instrument.product_type,
        symbol=instrument.symbol,
        coverage_start=start,
        coverage_end=end,
        complete=complete,
        retrieved_at=retrieved_at,
        verified_at=verified_at,
        valid_until=valid_until,
        source_url=SOURCE,
    )


def action_event(
    instrument: Instrument,
    *,
    event_id: str = "event-1",
    effective_at: datetime = BASE + timedelta(days=2),
    announced_at: datetime | None = BASE + timedelta(days=1),
    retrieved_at: datetime = BASE + timedelta(days=3),
    verified_at: datetime = BASE + timedelta(days=3),
    action_type: str = "stock_split",
    factor: Decimal | None = Decimal("10"),
) -> CorporateActionEvent:
    return CorporateActionEvent(
        event_id=event_id,
        exchange_id=instrument.exchange_id,
        market_type=instrument.market_type,
        product_type=instrument.product_type,
        symbol=instrument.symbol,
        action_type=action_type,
        effective_at=effective_at,
        announced_at=announced_at,
        retrieved_at=retrieved_at,
        verified_at=verified_at,
        source_url=SOURCE,
        price_adjustment_factor=factor,
    )


def catalogue(
    instrument: Instrument,
    *,
    events: tuple[CorporateActionEvent, ...] = (),
    coverage: tuple[CorporateActionCoverage, ...] | None = None,
    version: str = "test-catalogue-v1",
    generated_at: datetime = BASE + timedelta(days=4),
) -> CorporateActionCatalogue:
    return CorporateActionCatalogue(
        version=version,
        generated_at=generated_at,
        events=events,
        coverage=coverage if coverage is not None else (complete_coverage(instrument),),
    )


def test_instrument_identity_includes_exchange_market_product_and_symbol() -> None:
    spot = selected_instrument()
    futures = selected_instrument(product_type="perpetual")
    other_exchange = selected_instrument(exchange_id="other")

    assert instrument_identity(spot) == "binance|crypto|spot|BTEST/USDT"
    assert instrument_identity(futures) != instrument_identity(spot)
    assert instrument_identity(other_exchange) != instrument_identity(spot)


def test_explicit_complete_empty_history_is_eligible() -> None:
    selected = selected_instrument()
    current = catalogue(selected)

    assessment = current.assess_window(
        selected,
        BASE + timedelta(hours=1),
        BASE + timedelta(hours=2),
        checked_at=BASE + timedelta(days=5),
    )

    assert assessment.eligible is True
    assert assessment.reason is None
    assert assessment.source_url == SOURCE


def test_missing_coverage_fails_closed_even_when_event_list_is_empty() -> None:
    selected = selected_instrument()
    current = catalogue(selected, coverage=())

    assessment = current.assess_window(
        selected,
        BASE + timedelta(hours=1),
        BASE + timedelta(hours=2),
        checked_at=BASE + timedelta(days=5),
    )

    assert assessment.eligible is False
    assert assessment.reason == "coverage_missing"
    with pytest.raises(CorporateActionWindowRejected):
        current.require_clear_window(
            selected,
            BASE + timedelta(hours=1),
            BASE + timedelta(hours=2),
            checked_at=BASE + timedelta(days=5),
        )



def test_conflicting_incomplete_coverage_overrides_a_complete_coverage_record() -> None:
    selected = selected_instrument()
    current = catalogue(
        selected,
        coverage=(
            complete_coverage(selected),
            complete_coverage(
                selected,
                complete=False,
                start=BASE,
                end=BASE + timedelta(days=10),
            ),
        ),
    )

    assessment = current.assess_window(
        selected,
        BASE + timedelta(hours=1),
        BASE + timedelta(hours=2),
        checked_at=BASE + timedelta(days=5),
    )

    assert assessment.eligible is False
    assert assessment.reason == "coverage_incomplete"


def test_split_event_requires_a_verified_price_basis_factor() -> None:
    selected = selected_instrument()
    with pytest.raises(CorporateActionCatalogueError, match="require a verified"):
        action_event(selected, factor=None)

def test_incomplete_source_coverage_fails_closed() -> None:
    selected = selected_instrument()
    current = catalogue(
        selected,
        coverage=(complete_coverage(selected, complete=False),),
    )

    assessment = current.assess_window(
        selected,
        BASE + timedelta(hours=1),
        BASE + timedelta(hours=2),
        checked_at=BASE + timedelta(days=5),
    )

    assert assessment.eligible is False
    assert assessment.reason == "coverage_incomplete"


def test_stale_source_coverage_fails_closed() -> None:
    selected = selected_instrument()
    current = catalogue(
        selected,
        coverage=(complete_coverage(
            selected,
            valid_until=BASE + timedelta(days=2),
        ),),
    )

    assessment = current.assess_window(
        selected,
        BASE + timedelta(hours=1),
        BASE + timedelta(hours=2),
        checked_at=BASE + timedelta(days=5),
    )

    assert assessment.eligible is False
    assert assessment.reason == "coverage_stale"


def test_coverage_must_span_the_entire_window() -> None:
    selected = selected_instrument()
    current = catalogue(
        selected,
        coverage=(complete_coverage(
            selected,
            start=BASE + timedelta(hours=1, minutes=30),
            end=BASE + timedelta(days=10),
        ),),
    )

    assessment = current.assess_window(
        selected,
        BASE + timedelta(hours=1),
        BASE + timedelta(hours=2),
        checked_at=BASE + timedelta(days=5),
    )

    assert assessment.eligible is False
    assert assessment.reason == "coverage_range_incomplete"


def test_split_boundary_inside_window_is_rejected() -> None:
    selected = selected_instrument()
    effective = BASE + timedelta(days=2)
    event = action_event(selected, effective_at=effective)
    current = catalogue(selected, events=(event,))

    assessment = current.assess_window(
        selected,
        BASE + timedelta(days=1),
        BASE + timedelta(days=3),
        checked_at=BASE + timedelta(days=5),
    )

    assert assessment.eligible is False
    assert assessment.reason == "corporate_action_boundary"
    assert assessment.event_id == "event-1"
    assert assessment.source_url == SOURCE


def test_action_at_window_end_is_rejected_but_action_at_start_is_not_crossing() -> None:
    selected = selected_instrument()
    end_event = action_event(selected, effective_at=BASE + timedelta(days=3))
    end_catalogue = catalogue(selected, events=(end_event,))

    end_assessment = end_catalogue.assess_window(
        selected,
        BASE + timedelta(days=1),
        BASE + timedelta(days=3),
        checked_at=BASE + timedelta(days=5),
    )
    assert end_assessment.eligible is False
    assert end_assessment.reason == "corporate_action_boundary"

    start_event = action_event(selected, effective_at=BASE + timedelta(days=1))
    start_catalogue = catalogue(selected, events=(start_event,))
    start_assessment = start_catalogue.assess_window(
        selected,
        BASE + timedelta(days=1),
        BASE + timedelta(days=3),
        checked_at=BASE + timedelta(days=5),
    )
    assert start_assessment.eligible is True


def test_later_announcement_and_receipt_do_not_backdate_effective_boundary() -> None:
    selected = selected_instrument()
    event = action_event(
        selected,
        effective_at=BASE + timedelta(days=2),
        announced_at=BASE + timedelta(days=4),
        retrieved_at=BASE + timedelta(days=5),
        verified_at=BASE + timedelta(days=5),
    )
    current = catalogue(
        selected,
        events=(event,),
        generated_at=BASE + timedelta(days=5),
    )

    assessment = current.assess_window(
        selected,
        BASE + timedelta(days=1),
        BASE + timedelta(days=3),
        checked_at=BASE + timedelta(days=6),
    )

    assert assessment.eligible is False
    assert assessment.reason == "corporate_action_boundary"


def test_event_not_yet_retrieved_at_check_time_still_fails_closed() -> None:
    selected = selected_instrument()
    event = action_event(
        selected,
        effective_at=BASE + timedelta(days=2),
        retrieved_at=BASE + timedelta(days=3),
        verified_at=BASE + timedelta(days=4),
    )
    current = catalogue(
        selected,
        events=(event,),
        generated_at=BASE + timedelta(days=4),
    )

    assessment = current.assess_window(
        selected,
        BASE + timedelta(days=1),
        BASE + timedelta(days=3),
        checked_at=BASE + timedelta(days=3, hours=1),
    )

    assert assessment.eligible is False
    assert assessment.reason == "event_not_yet_verified"


def test_same_symbol_in_another_product_does_not_match_event_or_coverage() -> None:
    selected = selected_instrument()
    other_product = selected_instrument(product_type="perpetual")
    event = action_event(selected)
    current = catalogue(selected, events=(event,))

    assessment = current.assess_window(
        other_product,
        BASE + timedelta(days=1),
        BASE + timedelta(days=3),
        checked_at=BASE + timedelta(days=5),
    )

    assert assessment.eligible is False
    assert assessment.reason == "coverage_missing"


def test_multiple_actions_are_sorted_and_first_crossing_is_reported() -> None:
    selected = selected_instrument()
    later = action_event(
        selected,
        event_id="later",
        effective_at=BASE + timedelta(days=3),
        factor=Decimal("8"),
    )
    earlier = action_event(
        selected,
        event_id="earlier",
        effective_at=BASE + timedelta(days=2),
        factor=Decimal("0.125"),
    )
    current = catalogue(selected, events=(later, earlier))

    assessment = current.assess_window(
        selected,
        BASE + timedelta(days=1),
        BASE + timedelta(days=4),
        checked_at=BASE + timedelta(days=5),
    )

    assert assessment.reason == "corporate_action_boundary"
    assert assessment.event_id == "earlier"
    assert tuple(item.event_id for item in current.events) == ("earlier", "later")


def test_future_generated_catalogue_is_not_used_before_generation() -> None:
    selected = selected_instrument()
    current = catalogue(
        selected,
        generated_at=BASE + timedelta(days=5),
    )

    assessment = current.assess_window(
        selected,
        BASE + timedelta(hours=1),
        BASE + timedelta(hours=2),
        checked_at=BASE + timedelta(days=4),
    )

    assert assessment.eligible is False
    assert assessment.reason == "catalogue_not_yet_generated"


def test_fingerprint_is_stable_for_freshness_refresh_but_changes_for_revision() -> None:
    selected = selected_instrument()
    original_event = action_event(
        selected,
        retrieved_at=BASE + timedelta(days=3),
        verified_at=BASE + timedelta(days=3),
    )
    refreshed_event = action_event(
        selected,
        retrieved_at=BASE + timedelta(days=6),
        verified_at=BASE + timedelta(days=6),
    )
    original_coverage = complete_coverage(
        selected,
        retrieved_at=BASE + timedelta(days=3),
        verified_at=BASE + timedelta(days=3),
        valid_until=BASE + timedelta(days=10),
    )
    refreshed_coverage = complete_coverage(
        selected,
        retrieved_at=BASE + timedelta(days=6),
        verified_at=BASE + timedelta(days=6),
        valid_until=BASE + timedelta(days=20),
    )

    original = catalogue(
        selected,
        events=(original_event,),
        coverage=(original_coverage,),
        generated_at=BASE + timedelta(days=3),
    )
    refreshed = catalogue(
        selected,
        events=(refreshed_event,),
        coverage=(refreshed_coverage,),
        generated_at=BASE + timedelta(days=6),
    )
    revised = catalogue(
        selected,
        events=(refreshed_event,),
        coverage=(refreshed_coverage,),
        version="test-catalogue-v2",
        generated_at=BASE + timedelta(days=6),
    )

    assert original.fingerprint == refreshed.fingerprint
    assert original.fingerprint != revised.fingerprint


def test_catalogue_provenance_and_exclusion_diagnostics_are_json_serializable() -> None:
    selected = selected_instrument()
    event = action_event(selected)
    current = catalogue(selected, events=(event,))
    diagnostics = CorporateActionDiagnostics()
    assessment = current.assess_window(
        selected,
        BASE + timedelta(days=1),
        BASE + timedelta(days=3),
        checked_at=BASE + timedelta(days=5),
    )
    diagnostics.record(
        stage="outcome_window",
        instrument_key=assessment.instrument_key,
        horizon="1h",
        reason=assessment.reason or "unknown",
    )

    provenance = current.provenance_payload()
    counters = diagnostics.to_payload()

    assert provenance["version"] == "test-catalogue-v1"
    assert provenance["events"][0]["source_url"] == SOURCE
    assert counters["total_exclusions"] == 1
    assert counters["totals_by_reason"] == {"corporate_action_boundary": 1}
    json.dumps({"catalogue": provenance, "diagnostics": counters})


def test_catalogue_json_requires_strict_boolean_completeness() -> None:
    payload = {
        "schema_version": 1,
        "version": "strict-bool-test",
        "generated_at": BASE.isoformat(),
        "events": [],
        "coverage": [{
            "exchange_id": "binance",
            "market_type": "crypto",
            "product_type": "spot",
            "symbol": "BTEST/USDT",
            "coverage_start": (BASE - timedelta(days=1)).isoformat(),
            "coverage_end": (BASE + timedelta(days=1)).isoformat(),
            "complete": "yes",
            "retrieved_at": BASE.isoformat(),
            "verified_at": BASE.isoformat(),
            "valid_until": (BASE + timedelta(days=2)).isoformat(),
            "source_url": SOURCE,
        }],
    }

    with pytest.raises(CorporateActionCatalogueError, match="must be boolean"):
        CorporateActionCatalogue.from_json(json.dumps(payload))


def test_catalogue_rejects_insecure_source_urls_and_naive_timestamps() -> None:
    selected = selected_instrument()
    with pytest.raises(CorporateActionCatalogueError, match="HTTPS"):
        replace(complete_coverage(selected), source_url="http://example.com/source")
    with pytest.raises(CorporateActionCatalogueError, match="timezone-aware"):
        replace(
            complete_coverage(selected),
            coverage_start=datetime(2026, 1, 1),
        )


def test_missing_catalogue_file_loads_unconfigured_and_fails_closed(tmp_path) -> None:
    selected = selected_instrument()
    missing = CorporateActionCatalogue.load(tmp_path / "not-created.json")

    assert missing.events == ()
    assert missing.coverage == ()
    assessment = missing.assess_window(
        selected,
        BASE + timedelta(hours=1),
        BASE + timedelta(hours=2),
    )
    assert assessment.eligible is False
    assert assessment.reason == "coverage_missing"


def test_binance_event_source_rejects_lookalike_non_official_domains() -> None:
    selected = selected_instrument()
    with pytest.raises(CorporateActionCatalogueError, match="official Binance domain"):
        replace(
            complete_coverage(selected),
            source_url="https://binance.com.attacker.example/corporate-action",
        )


def test_invalid_event_records_have_a_distinct_catalogue_error_reason() -> None:
    payload = {
        "schema_version": 1,
        "version": "invalid-event-test",
        "generated_at": BASE.isoformat(),
        "events": [{"event_id": "missing-required-fields"}],
        "coverage": [],
    }

    with pytest.raises(CorporateActionCatalogueError) as rejected:
        CorporateActionCatalogue.from_json(json.dumps(payload))

    assert rejected.value.reason == "invalid_event_record"


def test_boolean_is_not_accepted_as_an_integer_catalogue_schema_version() -> None:
    payload = {
        "schema_version": True,
        "version": "invalid-schema-test",
        "generated_at": BASE.isoformat(),
        "events": [],
        "coverage": [],
    }

    with pytest.raises(CorporateActionCatalogueError, match="schema_version must be an integer"):
        CorporateActionCatalogue.from_json(json.dumps(payload))
