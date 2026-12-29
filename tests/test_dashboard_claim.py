from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from software_factory import dashboard
from software_factory.runlog import Entry

NOW = datetime(2026, 3, 8, 9, 55, tzinfo=UTC)


@pytest.mark.parametrize(
    "name, minutes", [("supervised-secret", 15), ("private-run", 120)]
)
def test_queue_uses_last_activity_and_exact_expiry(name, minutes):
    log = [
        Entry(NOW - timedelta(hours=5), name, "start", 7),
        Entry(NOW, name, "heartbeat"),
    ]
    deadline = NOW + timedelta(minutes=minutes)
    active = dashboard.page(log, UTC, now=deadline - timedelta(seconds=1))
    assert "Claim active until" in active and "Last heartbeat" in active
    expired = dashboard.page(log, UTC, now=deadline)
    assert "Claim expired" in expired and name not in expired
    assert "In progress (1)" in expired


def test_shared_claim_survives_project_filter_and_clock_change():
    log = [Entry(NOW, "supervised-hidden", "build", 3, "owner/private")]
    zone = ZoneInfo("America/Los_Angeles")
    for page in (
        dashboard.page([], zone, full_log=log, now=NOW),
        dashboard.page_of_all([], log, zone, now=NOW),
    ):
        assert page.count("Queue snapshot") == 1
        assert "01:55:00-08:00" in page and "03:10:00-07:00" in page
        assert "owner/private" not in page and "hidden" not in page


def test_explicit_stop_takes_precedence():
    page = dashboard.page([Entry(NOW, "a", "stop")], UTC, now=NOW + timedelta(days=1))
    assert "released its claim" in page and "expired" not in page
    assert "Queue snapshot" not in dashboard.page([], UTC)
