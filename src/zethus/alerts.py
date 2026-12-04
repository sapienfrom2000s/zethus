from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, TypeGuard

SERVICE_LABEL = "service"


@dataclass(frozen=True)
class Alert:
    service: str
    alert_name: str
    severity: str
    started_at: datetime
    description: str

    @property
    def dedup_key(self) -> str:
        return f"{self.service}/{self.alert_name}"

    def to_json(self) -> dict[str, str]:
        return {
            "service": self.service,
            "alert_name": self.alert_name,
            "severity": self.severity,
            "started_at": self.started_at.isoformat(),
            "description": self.description,
        }


class InvalidPayload(Exception):
    pass


def normalize_alertmanager(payload: object) -> tuple[list[tuple[Alert, dict[str, Any]]], int]:
    if not isinstance(payload, dict):
        raise InvalidPayload("payload is not a JSON object")
    raw_alerts = payload.get("alerts")
    if not isinstance(raw_alerts, list):
        raise InvalidPayload("payload has no 'alerts' list")

    alerts = []
    for raw in raw_alerts:
        if not isinstance(raw, dict):
            raise InvalidPayload("an entry in 'alerts' is not a JSON object")
        alert = _normalize_one(raw)
        if alert is not None:
            alerts.append((alert, raw))
    return alerts, len(raw_alerts) - len(alerts)


def _normalize_one(raw: dict[str, Any]) -> Alert | None:
    if raw.get("status") == "resolved":
        return None

    labels = raw.get("labels")
    if not isinstance(labels, dict):
        raise InvalidPayload("an alert has no 'labels' object")
    service = labels.get(SERVICE_LABEL)
    alert_name = labels.get("alertname")
    # No service label means we cannot map the alert to a service.
    if not _is_text(service) or not _is_text(alert_name):
        return None

    severity = labels.get("severity")
    annotations = raw.get("annotations")
    annotations = annotations if isinstance(annotations, dict) else {}
    description = annotations.get("description") or annotations.get("summary") or ""

    return Alert(
        service=service,
        alert_name=alert_name,
        severity=severity if _is_text(severity) else "unknown",
        started_at=_parse_time(raw.get("startsAt")),
        description=description if isinstance(description, str) else "",
    )


def _is_text(value: object) -> TypeGuard[str]:
    return isinstance(value, str) and value != ""


def _parse_time(value: object) -> datetime:
    if not isinstance(value, str):
        raise InvalidPayload("an alert has no 'startsAt' timestamp")
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError as e:
        raise InvalidPayload(f"cannot read 'startsAt' timestamp: {value}") from e
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=UTC)
    return parsed
