# -*- coding: utf-8 -*-
"""
Utility Tests
"""

from datetime import datetime, timezone

import fudgeo.util as util
from fudgeo.geometry import Point
from fudgeo.geopkg import GeoPackage, SpatialReferenceSystem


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


def test_get_extent_ignores_null_geometries(tmp_path):
    """
    Test get extent ignores null geometries
    """
    srs = SpatialReferenceSystem("WGS 84", "EPSG", 4326, 'GEOGCS["WGS 84"]')
    gp = GeoPackage.create(tmp_path / 'test.gpkg')
    fc = gp.create_feature_class("pts", srs=srs, shape_type="POINT")
    with gp.connection as conn:
        conn.execute("INSERT INTO pts (SHAPE) VALUES (?)", (
            Point(x=1.0, y=2.0, srs_id=4326),))
        conn.execute("INSERT INTO pts (SHAPE) VALUES (?)", (None,))

    assert util.get_extent(fc) == (1.0, 2.0, 1.0, 2.0)
# End test_get_extent_ignores_null_geometries function


if __name__ == '__main__':  # pragma: no cover
    pass
