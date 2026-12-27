# -*- coding: utf-8 -*-
"""
Register Converters and Adapters
"""


from datetime import date, datetime, timedelta, timezone
from functools import partial
from sqlite3 import register_adapter, register_converter
from typing import Any, TYPE_CHECKING

from numpy import (
    int16, int32, int64, int8, int_, intc, intp, long, longlong, short, uint,
    uint16, uint32, uint64, uint8, uintc, uintp, ulong, ulonglong, ushort)

from fudgeo.enumeration import OnInvalid, ShapeType
from fudgeo.geometry.util import (
    lazy_unpack_shapely, lazy_unpack_wkb, unpack_header)

try:
    import shapely
    version = float('.'.join(shapely.__version__.split('.', maxsplit=2)[:2]))
    HAS_SHAPELY_ZM_SUPPORT: bool = version >= 2.1
except ImportError:
    version = shapely = None
    HAS_SHAPELY_ZM_SUPPORT = False

from fudgeo.constant import EMPTY, HEADER_OFFSET, SHAPELY, WKB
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
    from shapely.geometry.base import BaseGeometry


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
    _register_fudgeo_geometry()
    _register_shapely_geometry()
    _register_wkb()
    _register_numpy_integers()
    _add_st_functions(connection)
    register_converter('timestamp', _convert_datetime)
    register_converter('datetime', _convert_datetime)
    register_converter('date', _convert_date)
    register_adapter(date, _adapt_date)
    register_adapter(datetime, _adapt_datetime)
# End geopackage_registration function


def _register_fudgeo_geometry() -> None:
    """
    Register adapters and converters with SQLite for fudgeo geometry
    """
    for lookup in FUDGEO_GEOMETRY_LOOKUP.values():
        for cls in lookup.values():
            register_adapter(cls, _adapt_fudgeo_geometry)
            register_converter(cls.__name__, cls.from_gpkg)
# End _register_fudgeo_geometry function


def _register_shapely_geometry() -> None:
    """
    Register adapters and converters with SQLite for shapely geometry
    """
    if not HAS_SHAPELY_ZM_SUPPORT:
        return
    from shapely import (
        Point, LineString, Polygon, MultiPoint, MultiLineString, MultiPolygon)
    classes = (Point, LineString, Polygon,
               MultiPoint, MultiLineString, MultiPolygon)
    for cls in classes:
        register_adapter(cls, _adapt_shapely_geometry)
    by_shape_type = {cls().geom_type.upper(): cls for cls in classes}
    for shape_type, lookup in FUDGEO_GEOMETRY_LOOKUP.items():
        for fudgeo_cls in lookup.values():
            for enum in OnInvalid:
                value = enum.value
                if shape_type == ShapeType.point:
                    func = partial(_convert_shapely_point, on_invalid=value)
                else:
                    cls = by_shape_type[shape_type]
                    func = partial(_convert_shapely_geometry,
                                   cls=cls, on_invalid=value)
                register_converter(
                    f'{SHAPELY}{fudgeo_cls.__name__}{value.title()}', func)
# End _register_shapely_geometry function


def _register_wkb() -> None:
    """
    Register Converter for WKB
    """
    # NOTE srs_id value not important the end result of unpacking is only WKB
    srs_id = 0
    for shape_type, lookup in FUDGEO_GEOMETRY_LOOKUP.items():
        for cls in lookup.values():
            if shape_type == ShapeType.point:
                empty = cls.empty(srs_id).wkb
            else:
                empty = cls([], srs_id=srs_id).wkb
            register_converter(
                f'{WKB}{cls.__name__}', partial(
                    lazy_unpack_wkb, empty_value=empty))
# End _register_wkb function


def _adapt_fudgeo_geometry(val: 'AbstractGeometry') -> bytes:
    """
    Adapt fudgeo Geometry to GeoPackage
    """
    return val.to_gpkg()
# End _adapt_fudgeo_geometry function


def _adapt_shapely_geometry(val: 'BaseGeometry') -> bytes:
    """
    Adapt shapely Geometry to GeoPackage
    """
    has_z, has_m = val.has_z, val.has_m
    cls = FUDGEO_GEOMETRY_LOOKUP[val.geom_type.upper()][has_z, has_m]
    return cls.from_wkb(val.wkb, srs_id=shapely.get_srid(val)).to_gpkg()
# End _adapt_shapely_geometry function


def _convert_shapely_point(val: bytes, on_invalid: str) -> 'BaseGeometry':
    """
    Convert a GeoPackage Point to Shapely Point
    """
    srs_id, _, offset, _ = unpack_header(val[:HEADER_OFFSET])
    # noinspection bad-argument-type
    return shapely.set_srid(shapely.from_wkb(
        val[offset:], on_invalid=on_invalid), srs_id)
# End _convert_shapely_point function


def _convert_shapely_geometry(val: bytes, cls: Any, on_invalid: str) \
        -> 'BaseGeometry':
    """
    Convert a GeoPackage Geometry to Shapely Geometry (non-point)
    """
    is_empty, srs_id, wkb = lazy_unpack_shapely(val)
    if is_empty:
        geom = cls()
    else:
        # noinspection bad-argument-type
        geom = shapely.from_wkb(wkb, on_invalid=on_invalid)
    return shapely.set_srid(geom, srs_id)
# End _convert_shapely_geometry function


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
