# -*- coding: utf-8 -*-
"""
Type Hint Aliases
"""


from datetime import datetime
from typing import Optional, TYPE_CHECKING, TypeAlias, Union

from fudgeo.enumeration import ConstraintType


if TYPE_CHECKING:  # pragma: no cover
    from fudgeo.geopkg import (
        AbstractGeoPackage, FeatureClass, Field, GeoPackage,
        MemoryGeoPackage, Table)
    from fudgeo.extension.metadata import (
        GeoPackageReference, TableReference, ColumnReference,
        RowReference, RowColumnReference)
    from fudgeo.extension.schema import (
        EnumerationConstraint, GlobConstraint, RangeConstraint)
    from fudgeo.geometry.linestring import (
        LineString, LineStringZ, LineStringM, LineStringZM)
    from fudgeo.geometry.polygon import (
        LinearRing, LinearRingZ, LinearRingM, LinearRingZM,
        Polygon, PolygonZ, PolygonM, PolygonZM)


GPKG: TypeAlias = Union['GeoPackage', 'MemoryGeoPackage', 'AbstractGeoPackage']

INT: TypeAlias = Optional[int]
BOOL: TypeAlias = Optional[bool]
DATE: TypeAlias = Optional[datetime]
FLOAT: TypeAlias = Optional[float]
STRING: TypeAlias = Optional[str]
BYTE_ARRAY: TypeAlias = Optional[bytearray]


NAMES: TypeAlias = tuple[str, ...] | list[str]
FIELD_NAMES: TypeAlias = NAMES

TABLE: TypeAlias = Union['Table', 'FeatureClass']
FIELDS: TypeAlias = tuple['Field', ...] | list['Field']


REFERENCE_RECORD: TypeAlias = tuple[str, STRING, STRING, INT, datetime, int, INT]
REFERENCE_NON_ROW: TypeAlias = Union['GeoPackageReference', 'TableReference', 'ColumnReference']
REFERENCE: TypeAlias = Union[REFERENCE_NON_ROW, 'RowReference', 'RowColumnReference']
REFERENCES: TypeAlias = REFERENCE | tuple[REFERENCE, ...] | list[REFERENCE]
REFERENCE_ITERABLE: TypeAlias = list[REFERENCE] | list[REFERENCE_NON_ROW]


RECORDS: TypeAlias = list[tuple[ConstraintType, str, STRING, FLOAT, INT, FLOAT, INT, STRING]]
CONSTRAINT: TypeAlias = Union['EnumerationConstraint', 'GlobConstraint', 'RangeConstraint']
CONSTRAINTS: TypeAlias = CONSTRAINT | list[CONSTRAINT] | tuple[CONSTRAINT, ...]
CONSTRAINT_ITERABLE: TypeAlias = list[CONSTRAINT] | tuple[CONSTRAINT, ...]


NONES: TypeAlias = tuple[None, None, None, None]
DOUBLE: TypeAlias = tuple[float, float]
TRIPLE: TypeAlias = tuple[float, float, float]
QUADRUPLE: TypeAlias = tuple[float, float, float, float]
COORDINATES: TypeAlias = list[DOUBLE] | list[TRIPLE] | list[QUADRUPLE]


GEOMS: TypeAlias = list['LineString'] | list['LinearRing'] | list['Polygon']
GEOMS_Z: TypeAlias = list['LineStringZ'] | list['LinearRingZ'] | list['PolygonZ']
GEOMS_M: TypeAlias = list['LineStringM'] | list['LinearRingM'] | list['PolygonM']
GEOMS_ZM: TypeAlias = list['LineStringZM'] | list['LinearRingZM'] | list['PolygonZM']


if __name__ == '__main__':  # pragma: no cover
    pass
