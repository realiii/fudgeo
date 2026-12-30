# -*- coding: utf-8 -*-
"""
Utility Functions
"""


from datetime import datetime, timezone
from math import nan
from re import IGNORECASE, compile as recompile
from typing import Callable, Match, Optional, TYPE_CHECKING

try:
    from bottleneck import nanmax, nanmin
except ModuleNotFoundError:  # pragma: no cover
    from numpy import nanmax, nanmin

from fudgeo.constant import FETCH_SIZE
from fudgeo.enumeration import ShapeType
from fudgeo.sql import KEYWORDS


if TYPE_CHECKING:  # pragma: no cover
    from geopkg import FeatureClass

# noinspection bad-assignment
NAME_MATCHER: Callable[[str], Optional[Match[str]]] = (
    recompile(r'^[A-Z]\w*$', IGNORECASE).match)


def escape_name(name: str) -> str:
    """
    Escape Name
    """
    if _is_invalid_name(name):
        name = f'"{name}"'
    return name
# End escape_name function


def _is_invalid_name(name: str) -> bool:
    """
    Is invalid name
    """
    return (not name.strip() or
            name.upper() in KEYWORDS or
            not NAME_MATCHER(name))
# End _is_invalid_name function


def _is_invalid_with_raise(name: str, msg_name: str) -> str:
    """
    Is invalid name, raise exception if invalid
    """
    if _is_invalid_name(name):
        raise ValueError(f'Invalid field name for {msg_name} column: {name}')
    return name
# End _is_invalid_with_raise function


def check_geometry_name(name: str) -> str:
    """
    Check geometry name
    """
    return _is_invalid_with_raise(name, msg_name='geometry')
# End check_geometry_name function


def check_primary_name(name: str) -> str:
    """
    Check primary key name
    """
    return _is_invalid_with_raise(name, msg_name='primary key')
# End check_primary_name function


def now() -> str:
    """
    Formatted Now
    """
    return datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%S.%fZ')
# End now method


def get_extent(fc: 'FeatureClass') -> tuple[float, float, float, float]:
    """
    Returns feature class extent as min_x, min_y, max_x, max_y,
    """
    if fc.is_empty:  # pragma: no cover
        return nan, nan, nan, nan
    xs, ys = [], []
    geom_name = fc.geometry_column_name
    geom = f'{geom_name} "[{fc.geometry_type}]"'
    is_point = fc.geometry_type.upper().startswith(ShapeType.point)
    # noinspection bad-context-manager
    with fc.geopackage.connection as conn:
        cursor = conn.execute(f"""
            SELECT {geom}
            FROM {fc.escaped_name}
            WHERE {geom_name} IS NOT NULL
        """)
        while features := cursor.fetchmany(FETCH_SIZE):
            if is_point:
                for geom, in features:
                    xs.append(geom.x)
                    ys.append(geom.y)
            else:
                for geom, in features:
                    envelope = geom.envelope
                    xs.extend((envelope.min_x, envelope.max_x))
                    ys.extend((envelope.min_y, envelope.max_y))
    return nanmin(xs), nanmin(ys), nanmax(xs), nanmax(ys)
# End get_extent function


if __name__ == '__main__':  # pragma: no cover
    pass
