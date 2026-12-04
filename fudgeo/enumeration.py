# -*- coding: utf-8 -*-
"""
Enums
"""


from enum import IntEnum, StrEnum


class GPKGFlavors(StrEnum):
    """
    GeoPackage Flavors mostly meaning which default srs definitions to use.
    Basically which 4326 definition to insert into the SRS table to start with.
    """
    esri = 'ESRI'
    epsg = 'EPSG'
# End GPKGFlavors class


class DataType(StrEnum):
    """
    Data Types
    """
    features = 'features'
    attributes = 'attributes'
    tiles = 'tiles'
# End DataType class


class ShapeType(StrEnum):
    """
    Shape Types
    """
    point = 'POINT'
    linestring = 'LINESTRING'
    polygon = 'POLYGON'
    multi_point = 'MULTIPOINT'
    multi_linestring = 'MULTILINESTRING'
    multi_polygon = 'MULTIPOLYGON'
# End ShapeType class


class OnInvalid(StrEnum):
    """
    On Invalid Options for Shapely
    """
    raise_ = 'raise'
    fix = 'fix'
    ignore = 'ignore'
# End OnInvalid class


class GeometryOption(StrEnum):
    """
    Geometry Option
    """
    fudgeo = 'fudgeo'
    shapely = 'shapely'
    wkb = 'wkb'
# End GeometryOption class


class FieldType(StrEnum):
    """
    Field Types
    """
    point = 'POINT'
    linestring = 'LINESTRING'
    polygon = 'POLYGON'
    multi_point = 'MULTIPOINT'
    multi_linestring = 'MULTILINESTRING'
    multi_polygon = 'MULTIPOLYGON'

    boolean = 'BOOLEAN'
    tinyint = 'TINYINT'
    smallint = 'SMALLINT'
    mediumint = 'MEDIUMINT'
    integer = 'INTEGER'
    float = 'FLOAT'
    double = 'DOUBLE'
    real = 'REAL'
    text = 'TEXT'
    blob = 'BLOB'
    date = 'DATE'
    timestamp = 'TIMESTAMP'
    datetime = 'DATETIME'
# End FieldType class


class EnvelopeCode(IntEnum):
    """
    Envelope Codes
    """
    empty = 0
    xy = 1
    xyz = 2
    xym = 3
    xyzm = 4
# End EnvelopeCode class


class MetadataScope(StrEnum):
    """
    Metadata Scopes
    """
    attribute = 'attribute'
    attribute_type = 'attributeType'
    catalog = 'catalog'
    collection_hardware = 'collectionHardware'
    collection_session = 'collectionSession'
    dataset = 'dataset'
    dimension_group = 'dimensionGroup'
    feature = 'feature'
    feature_type = 'featureType'
    field_session = 'fieldSession'
    model = 'model'
    non_geographic_dataset = 'nonGeographicDataset'
    schema = 'schema'
    series = 'series'
    service = 'service'
    software = 'software'
    style = 'style'
    taxonomy = 'taxonomy'
    tile = 'tile'
    undefined = 'undefined'
# End MetadataScope class


class MetadataReferenceScope(StrEnum):
    """
    Metadata Reference Scopes
    """
    geopackage = 'geopackage'
    table = 'table'
    column = 'column'
    row = 'row'
    row_col = 'row/col'
# End MetadataReferenceScope class


class ConstraintType(StrEnum):
    """
    Constraint Types
    """
    enum = 'enum'
    glob = 'glob'
    range_ = 'range'
# End ConstraintType class


class FieldPropertyType(StrEnum):
    """
    Field Property Types
    """
    alias = 'name'
    comment = 'description'
# End FieldPropertyType class


# NOTE aliases for backwards compatibility
GeometryType = ShapeType
SQLFieldType = FieldType


if __name__ == '__main__':  # pragma: no cover
    pass
