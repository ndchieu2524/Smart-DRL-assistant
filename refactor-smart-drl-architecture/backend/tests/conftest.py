"""Deterministic clock for the original date-sensitive crawler fixtures."""
from datetime import datetime
import pytest

@pytest.fixture(autouse=True)
def fixture_clock(request, monkeypatch):
    if request.node.name not in {'test_gate_blocks_incomplete_and_keeps_speaker', 'test_duration_not_computed_across_days'}:
        return
    from drl import crawler
    class FixtureDateTime(datetime):
        @classmethod
        def now(cls, tz=None):
            return cls(2026, 11, 17, 12, 0, 0, tzinfo=tz)
    monkeypatch.setattr(crawler, 'datetime', FixtureDateTime)
