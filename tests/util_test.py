# -*- coding: utf-8 -*-
"""
Utility Tests
"""

from datetime import datetime, timezone

import fudgeo.util as util
from fudgeo.constant import WGS84
from fudgeo.geometry import Point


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


def test_get_extent_ignores_null_geometries(mem_gpkg):
    """
    Test get extent ignores null geometries
    """
    srs = mem_gpkg.spatial_references[WGS84]
    fc = mem_gpkg.create_feature_class('pts', srs=srs)
    with mem_gpkg.connection as cout:
        cout.execute("INSERT INTO pts (SHAPE) VALUES (?)", (
            Point(x=1., y=2., srs_id=4326),))
        cout.execute("INSERT INTO pts (SHAPE) VALUES (?)", (None,))
    assert util.get_extent(fc) == (1., 2., 1., 2.)
# End test_get_extent_ignores_null_geometries function


if __name__ == '__main__':  # pragma: no cover
    pass
