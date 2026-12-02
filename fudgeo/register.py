# -*- coding: utf-8 -*-
"""
Register Converters and Adapters
"""


from datetime import date, datetime, timedelta, timezone
from sqlite3 import register_adapter, register_converter
from typing import TYPE_CHECKING

from numpy import (
    int16, int32, int64, int8, int_, intc, intp, long, longlong, short, uint,
    uint16, uint32, uint64, uint8, uintc, uintp, ulong, ulonglong, ushort)

from fudgeo.enumeration import ShapeType
from fudgeo.geometry.util import unpack_header

try:
    import shapely
    version = float('.'.join(shapely.__version__.split('.', maxsplit=2)[:2]))
    HAS_SHAPELY_ZM: bool = version >= 2.1
except ImportError:
    version = shapely = None
    HAS_SHAPELY_ZM = False

from fudgeo.constant import EMPTY, HEADER_OFFSET, SHAPELY
from fudgeo.extension.spatial import ST_FUNCS
from fudgeo.geometry import (
    LineString, LineStringM, LineStringZ, LineStringZM, MultiLineString,
    MultiLineStringM, MultiLineStringZ, MultiLineStringZM, MultiPoint,
    MultiPointM, MultiPointZ, MultiPointZM, MultiPolygon, MultiPolygonM,
    MultiPolygonZ, MultiPolygonZM, Point, PointM, PointZ, PointZM, Polygon,
    PolygonM, PolygonZ, PolygonZM)

if TYPE_CHECKING:  # pragma: no cover
    from sqlite3 import Connection
    from fudgeo.geometry.base import AbstractGeometry


FUDGEO_GEOMETRY_LOOKUP: dict[str, dict[tuple[bool, bool], Any]] = {
    ShapeType.point: {
        (False, False): Point,
        (True, False): PointZ,
        (False, True): PointM,
        (True, True): PointZM},
    ShapeType.multi_point: {
        (False, False): MultiPoint,
        (True, False): MultiPointZ,
        (False, True): MultiPointM,
        (True, True): MultiPointZM},
    ShapeType.linestring: {
        (False, False): LineString,
        (True, False): LineStringZ,
        (False, True): LineStringM,
        (True, True): LineStringZM},
    ShapeType.multi_linestring: {
        (False, False): MultiLineString,
        (True, False): MultiLineStringZ,
        (False, True): MultiLineStringM,
        (True, True): MultiLineStringZM},
    ShapeType.polygon: {
        (False, False): Polygon,
        (True, False): PolygonZ,
        (False, True): PolygonM,
        (True, True): PolygonZM},
    ShapeType.multi_polygon: {
        (False, False): MultiPolygon,
        (True, False): MultiPolygonZ,
        (False, True): MultiPolygonM,
        (True, True): MultiPolygonZM}
}


def geopackage_registration(connection: 'Connection') -> None:
    """
    GeoPackage Registration for Geometry, NumPy Integers, datetime, and date
    """
    _register_geometry()
    _register_numpy_integers()
    _add_st_functions(connection)
    register_converter('timestamp', _convert_datetime)
    register_converter('datetime', _convert_datetime)
    register_converter('date', _convert_date)
    register_adapter(date, _adapt_date)
    register_adapter(datetime, _adapt_datetime)
# End geopackage_registration function


def _adapt_geometry(val: 'AbstractGeometry') -> bytes:
    """
    Adapt Geometry to GeoPackage
    """
    return val.to_gpkg()
# End _adapt_geometry function


def _register_geometry() -> None:
    """
    Register adapters and converters for geometry / geopackage
    """
    classes = (
        Point, PointZ, PointM, PointZM, MultiPoint, MultiPointZ, MultiPointM,
        MultiPointZM, LineString, LineStringZ, LineStringM, LineStringZM,
        MultiLineString, MultiLineStringZ, MultiLineStringM, MultiLineStringZM,
        Polygon, PolygonZ, PolygonM, PolygonZM, MultiPolygon, MultiPolygonZ,
        MultiPolygonM, MultiPolygonZM)
    for cls in classes:
        register_adapter(cls, _adapt_geometry)
        register_converter(cls.__name__, cls.from_gpkg)
# End _register_geometry function


def _register_numpy_integers() -> None:
    """
    Register NumPy integers
    """
    for int_type in (
            int8, int16, int32, int64,
            intc, intp, int_,
            short, long, longlong,
            uint8, uint16, uint32, uint64,
            uintc, uintp, uint,
            ushort, ulong, ulonglong):
        register_adapter(int_type, int)
# End _register_numpy_integers function


def _add_st_functions(conn: 'Connection') -> None:
    """
    Add ST Functions
    """
    for name, func in ST_FUNCS.items():
        conn.create_function(name, 1, func)
# End _add_st_functions function


def _convert_date(val: bytes) -> date:
    """
    Convert Date
    """
    return _convert_datetime(val).date()
# End _convert_date function


def _convert_datetime(val: bytes) -> datetime:
    """
    Heavily Influenced by convert_timestamp from ../sqlite3/dbapi2.py,
    Added in support for timezone handling although the practice should
    be to resolve to UTC.
    """
    z = b'Z'
    dash = b'-'
    colon = b':'
    is_utc = val.endswith(z)
    val = val.rstrip(z)
    # NOTE split timestamps like b'2022-09-06T13:50:33'
    for separator in (b' ', b'T'):
        try:
            dt, tm = val.split(separator)
            break
        except ValueError:
            pass
    else:  # pragma: no cover
        if dash not in val:
            raise Exception(f"Could not split datetime: '{val}'")
        else:
            dt, tm = val, EMPTY
    year, month, day = map(int, dt.split(dash))
    tm, *micro = tm.split(b'.')
    tz = []
    factor = 0
    for token, scale in zip((b'+', dash), (1, -1)):
        if token in tm:
            tm, *tz = tm.split(token)
            factor = scale
            break
    try:
        hours, minutes, seconds = map(int, tm.split(colon))
    except ValueError:
        hours = minutes = seconds = 0
    try:
        if micro:
            micro = int('{:0<6.6}'.format(micro[0].decode()))
        else:
            micro = 0
    except (ValueError, TypeError):  # pragma: no cover
        micro = 0
    if tz:
        tz_hr, *tz_min = map(int, tz[0].split(colon))
        if tz_min:
            tz_min = tz_min[0]
        else:
            tz_min = 0
        tz_info = timezone(timedelta(
            hours=factor * tz_hr, minutes=factor * tz_min))
    else:
        if is_utc:
            tz_info = timezone.utc
        else:
            tz_info = None
    return datetime(year, month, day, hours, minutes, seconds,
                    micro, tzinfo=tz_info)
# End _convert_datetime function


def _adapt_date(val: date) -> str:
    """
    Adapt Date
    """
    if isinstance(val, datetime):
        val = val.date()
    return val.isoformat()
# End _adapt_date function


def _adapt_datetime(val: datetime) -> str:
    """
    Adapt Datetime
    """
    return val.isoformat(' ')
# End _adapt_datetime function


if __name__ == '__main__':  # pragma: no cover
    pass
