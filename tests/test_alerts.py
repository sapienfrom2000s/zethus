"""Webhook fixtures: an Alertmanager payload → the expected normalized alert."""

import json
from datetime import UTC, datetime
from pathlib import Path

import pytest

from zethus.alerts import Alert, InvalidPayload, normalize_alertmanager

FIXTURES = Path(__file__).parent / "fixtures" / "alertmanager"


def load(name: str) -> dict:
    with open(FIXTURES / f"{name}.json") as f:
        return json.load(f)


def test_one_firing_alert() -> None:
    alerts, skipped = normalize_alertmanager(load("firing_one"))

    assert skipped == 0
    assert len(alerts) == 1
    alert, raw = alerts[0]
    assert alert == Alert(
        service="checkout-api",
        alert_name="HighErrorRate",
        severity="critical",
        started_at=datetime(2026, 12, 3, 10, 15, 0, 123000, tzinfo=UTC),
        description="checkout-api returns errors on 12% of requests for 10 minutes.",
    )
    # The raw alert is kept as it came, for the run log.
    assert raw == load("firing_one")["alerts"][0]


def test_two_alerts_in_one_payload() -> None:
    alerts, skipped = normalize_alertmanager(load("firing_two"))

    assert skipped == 0
    assert [(a.service, a.alert_name) for a, _ in alerts] == [
        ("checkout-api", "HighErrorRate"),
        ("payment-worker", "PodCrashLooping"),
    ]
    # Second alert has no description, so the summary is used.
    assert alerts[1][0].description == "payment-worker is restarting again and again"


def test_resolved_alert_is_skipped() -> None:
    alerts, skipped = normalize_alertmanager(load("resolved"))

    assert alerts == []
    assert skipped == 1


def test_alert_without_service_label_is_skipped() -> None:
    alerts, skipped = normalize_alertmanager(load("no_service_label"))

    assert alerts == []
    assert skipped == 1


def test_alert_without_severity_gets_unknown() -> None:
    payload = load("firing_one")
    del payload["alerts"][0]["labels"]["severity"]

    alerts, _ = normalize_alertmanager(payload)

    assert alerts[0][0].severity == "unknown"


@pytest.mark.parametrize(
    "payload",
    [
        [],
        {},
        {"alerts": "not a list"},
        {"alerts": ["not an object"]},
        {"alerts": [{"status": "firing"}]},
        {"alerts": [{"status": "firing", "labels": {"alertname": "X", "service": "s"}}]},
        {
            "alerts": [
                {
                    "status": "firing",
                    "labels": {"alertname": "X", "service": "s"},
                    "startsAt": "yesterday",
                }
            ]
        },
    ],
)
def test_payload_we_cannot_read_is_rejected(payload: object) -> None:
    with pytest.raises(InvalidPayload):
        normalize_alertmanager(payload)


def test_dedup_key_and_json() -> None:
    alerts, _ = normalize_alertmanager(load("firing_one"))

    assert alerts[0][0].dedup_key == "checkout-api/HighErrorRate"
    assert alerts[0][0].to_json() == {
        "service": "checkout-api",
        "alert_name": "HighErrorRate",
        "severity": "critical",
        "started_at": "2026-12-03T10:15:00.123000+00:00",
        "description": "checkout-api returns errors on 12% of requests for 10 minutes.",
    }
