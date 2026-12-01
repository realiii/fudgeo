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


TABLE: TypeAlias = Union['Table', 'FeatureClass']
FIELDS: TypeAlias = Union[tuple['Field', ...], list['Field']]
FIELD_NAMES: TypeAlias = Union[tuple[str, ...], list[str]]


REFERENCE_RECORD: TypeAlias = tuple[
    str, STRING, STRING, INT, datetime, int, INT]
REFERENCE: TypeAlias = Union[
    'GeoPackageReference', 'TableReference', 'ColumnReference',
    'RowReference', 'RowColumnReference']
REFERENCES: TypeAlias = Union[REFERENCE, tuple[REFERENCE, ...], list[REFERENCE]]
REFERENCE_ITERABLE: TypeAlias = Union[tuple[REFERENCE, ...], list[REFERENCE]]


RECORDS: TypeAlias = list[tuple[ConstraintType, str, STRING, FLOAT, INT, FLOAT, INT, STRING]]
CONSTRAINT: TypeAlias = Union['EnumerationConstraint', 'GlobConstraint', 'RangeConstraint']
CONSTRAINTS: TypeAlias = CONSTRAINT | list[CONSTRAINT] | tuple[CONSTRAINT, ...]
CONSTRAINT_ITERABLE: TypeAlias = list[CONSTRAINT] | tuple[CONSTRAINT, ...]


NONES: TypeAlias = tuple[None, None, None, None]
DOUBLE: TypeAlias = tuple[float, float]
TRIPLE: TypeAlias = tuple[float, float, float]
QUADRUPLE: TypeAlias = tuple[float, float, float, float]
COORDINATES: TypeAlias = Union[list[DOUBLE], list[TRIPLE], list[QUADRUPLE]]


GEOMS: TypeAlias = Union[
    list['LineString'], list['LinearRing'], list['Polygon']]
GEOMS_Z: TypeAlias = Union[
    list['LineStringZ'], list['LinearRingZ'], list['PolygonZ']]
GEOMS_M: TypeAlias = Union[
    list['LineStringM'], list['LinearRingM'], list['PolygonM']]
GEOMS_ZM: TypeAlias = Union[
    list['LineStringZM'], list['LinearRingZM'], list['PolygonZM']]


if __name__ == '__main__':  # pragma: no cover
    pass
