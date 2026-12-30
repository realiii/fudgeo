# -*- coding: utf-8 -*-
"""
Utility Tests
"""

from datetime import datetime, timezone

import fudgeo.util as util


def test_now_uses_utc_and_formats_microseconds(monkeypatch):
    """
    Test now timestamp format and timezone
    """
    class FixedDateTime:
        @staticmethod
        def now(tz):
            assert tz is timezone.utc
            return datetime(2024, 1, 2, 3, 4, 5, 6789, tzinfo=tz)

    monkeypatch.setattr(util, 'datetime', FixedDateTime)
    assert util.now() == '2024-01-02T03:04:05.006789Z'
# End test_now_uses_utc_and_formats_microseconds function


if __name__ == '__main__':  # pragma: no cover
    pass
