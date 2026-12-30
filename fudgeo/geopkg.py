# -*- coding: utf-8 -*-
"""
GeoPackage
"""


from abc import ABCMeta, abstractmethod
from functools import cached_property
from math import isnan, nan
from operator import itemgetter
from pathlib import Path
from sqlite3 import DatabaseError, PARSE_COLNAMES, PARSE_DECLTYPES, connect
from typing import Any, Callable, Optional, TYPE_CHECKING, Type, Union

from fudgeo.alias import FIELDS, FIELD_NAMES, GPKG, INT, STRING
from fudgeo.constant import (
    ADD_PROPERTIES, COMMA_SPACE, FETCH_SIZE, FID, GPKG_EXT, MEMORY, MULTI,
    ROWID, SHAPE, SHAPELY, SHAPE_TYPE, SRS, WKB)
from fudgeo.context import ExecuteMany, ForeignKeys
from fudgeo.enumeration import (
    DataType, FieldPropertyType, FieldType, GPKGFlavors, GeometryOption,
    ShapeType, OnInvalid)
from fudgeo.extension.metadata import (
    Metadata, add_metadata_extension, copy_metadata, has_metadata_extension)
from fudgeo.extension.ogr import add_ogr_contents, has_ogr_contents
from fudgeo.extension.schema import (
    Schema, add_schema_extension, copy_schema, has_schema_extension)
from fudgeo.extension.spatial import add_spatial_index, drop_spatial_index
from fudgeo.register import HAS_SHAPELY_ZM_SUPPORT, geopackage_registration
from fudgeo.sql import (
    ADD_COLUMN, CHECK_SRS_EXISTS, CREATE_FEATURE_TABLE, CREATE_INDEX,
    CREATE_OGR_CONTENTS, CREATE_TABLE, CREATE_UNIQUE_INDEX, DEFAULT_EPSG_RECS,
    DEFAULT_ESRI_RECS, DELETE_COLUMN_METADATA_REFERENCE,
    DELETE_COLUMN_DATA_COLUMNS, DELETE_DATA_COLUMNS, DELETE_METADATA_REFERENCE,
    DELETE_OGR_CONTENTS, DROP_COLUMN, DROP_INDEX, INDEX_EXISTS,
    INSERT_GPKG_CONTENTS_SHORT, INSERT_GPKG_GEOM_COL, INSERT_GPKG_SRS,
    REMOVE_FEATURE_CLASS, REMOVE_OGR, REMOVE_TABLE, RENAME_COLUMN,
    RENAME_COLUMN_DATA_COLUMNS, RENAME_COLUMN_METADATA_REFERENCE,
    RENAME_DATA_COLUMNS, RENAME_FEATURE_CLASS, RENAME_METADATA_REFERENCE,
    RENAME_TABLE, SELECT_COUNT, SELECT_DATA_TYPE_AND_NAME, SELECT_DESCRIPTION,
    SELECT_EXTENT, SELECT_GEOMETRY_DEFINITION, SELECT_HAS_ROWS,
    SELECT_PRIMARY_KEY, SELECT_SPATIAL_REFERENCES, SELECT_SRS,
    SELECT_TABLES_BY_TYPE, SELECT_TABLE_FIELD_ALIAS_COMMENT, TABLE_EXISTS,
    UPDATE_EXTENT, UPDATE_GPKG_OGR_CONTENTS)
from fudgeo.util import (
    check_geometry_name, check_primary_name, escape_name, get_extent, now)


if TYPE_CHECKING:  # pragma: no cover
    from sqlite3 import Connection, Cursor


class Field:
    """
    Field Object for GeoPackage
    """
    def __init__(self, name: str, data_type: str, size: INT = None,
                 is_nullable: bool = True, default: Any = None, *,
                 alias: STRING = None, comment: STRING = None) -> None:
        """
        Initialize the Field class
        """
        super().__init__()
        self.name: str = name
        self.data_type: str = data_type
        self.size: INT = size
        self.is_nullable: bool = is_nullable
        self.default: Any = default
        self.alias: STRING = alias
        self.comment: STRING = comment
    # End init built-in

    def __repr__(self) -> str:
        """
        String representation
        """
        definition = f'{self.escaped_name} {self.data_type}'
        is_type = self.data_type in (FieldType.blob, FieldType.text)
        if self.size and is_type:
            definition = f'{definition}({self.size})'
        if default := self.default:
            if is_type:
                default = f"'{default}'"
            definition = f'{definition} default {default}'
        if not self.is_nullable:
            definition = f'{definition} NOT NULL'
        return definition
    # End repr built-in

    def __eq__(self, other: Any) -> bool:
        """
        Equality Implementation
        """
        if not isinstance(other, Field):  # pragma: no cover
            return NotImplemented
        return repr(self).casefold() == repr(other).casefold()
    # End eq built-int

    def __hash__(self) -> int:
        """
        Hash Implementation
        """
        return hash(repr(self).casefold())
    # End hash built-in

    @property
    def escaped_name(self) -> str:
        """
        Escaped Name, only adds quotes if needed
        """
        return escape_name(self.name)
    # End escaped_name property
# End Field class


class AbstractGeoPackage(metaclass=ABCMeta):
    """
    Abstract GeoPackage
    """
    def __init__(self, path: Path | str) -> None:
        """
        Initialize the AbstractGeoPackage class
        """
        super().__init__()
        self._path: Path | str = path
        self._conn: Optional['Connection'] = None
    # End init built-in

    def __getitem__(self, item: str) -> Optional[Union['Table', 'FeatureClass']]:
        """
        Get Item
        """
        cursor = self.connection.execute(SELECT_DATA_TYPE_AND_NAME, (item,))
        if not (result := cursor.fetchone()):  # pragma: no cover
            return None
        if None in result:  # pragma: no cover
            return None
        data_type, name = result
        if data_type == DataType.attributes:
            return Table(geopackage=self, name=name)
        elif data_type == DataType.features:
            return FeatureClass(geopackage=self, name=name)
        else:  # pragma: no cover
            return None
    # End get_item built-in

    def __enter__(self) -> 'AbstractGeoPackage':
        """
        Context Manager Enter
        """
        return self
    # End enter built-in

    def __exit__(self, exc_type, exc_val, exc_tb) -> bool:
        """
        Context Manager Exit
        """
        if self._conn:
            self._conn.close()
            self._conn = None
        return False
    # End exit built-in

    def _check_table_exists(self, table_name: str) -> bool:
        """
        Check existence of table
        """
        cursor = self.connection.execute(TABLE_EXISTS, (table_name,))
        return bool(cursor.fetchone())
    # End _check_table_exists method

    def _validate_inputs(self, fields: FIELDS, name: str,
                         overwrite: bool) -> FIELDS:
        """
        Validate Inputs
        """
        if not fields:
            fields = ()
        if not overwrite and self.exists(name):
            raise ValueError(f'Table {name} already exists in {self.path}')
        return fields
    # End _validate_inputs method

    def _get_table_objects(self, cls: Type['BaseTable'],
                           data_type: str) -> dict[str, 'BaseTable']:
        """
        Get Table Objects
        """
        cursor = self.connection.execute(
            SELECT_TABLES_BY_TYPE, (data_type,))
        return {name: cls(self, name) for name, in cursor.fetchall()}
    # End _get_table_objects method

    def _configure_connection(self, db: str) -> None:
        """
        Configure Connection
        """
        conn = connect(
            db, isolation_level='EXCLUSIVE',
            detect_types=PARSE_DECLTYPES | PARSE_COLNAMES)
        self._register_functions(conn)
        self._conn = conn
    # End _configure_connection method

    @staticmethod
    def _register_functions(connection: 'Connection') -> None:
        """
        Register Functions / Functionality
        """
        connection.execute("""PRAGMA foreign_keys = true""")
        geopackage_registration(connection)
    # End _register_functions method

    @property
    @abstractmethod
    def path(self) -> Path | str:  # pragma: no cover
        """
        Path
        """
        pass
    # End path property

    @property
    def connection(self) -> 'Connection':
        """
        Connection
        """
        if self._conn is None:
            self._configure_connection(str(self.path))
        # noinspection bad-return
        return self._conn
    # End connection property

    def add_spatial_reference(self, srs: 'SpatialReferenceSystem') -> None:
        """
        Add Spatial Reference
        """
        if self.check_srs_exists(srs.srs_id):
            return
        with self.connection as conn:
            conn.execute(INSERT_GPKG_SRS, srs.as_record())
    # End add_spatial_reference method

    def check_srs_exists(self, srs_id: int) -> bool:
        """
        Check if a SpatialReferenceSystem already exists in the table.
        Done purely by srs id here but could be done via wkt on definition.
        """
        cursor = self.connection.execute(CHECK_SRS_EXISTS, (srs_id,))
        return bool(cursor.fetchone())
    # End check_srs_exists method

    def enable_metadata_extension(self) -> bool:
        """
        Enable Metadata Extension in the GeoPackage.  Short circuit if
        already enabled.
        """
        if self.is_metadata_enabled:
            return True
        with self.connection as conn:
            add_metadata_extension(conn=conn)
        return True
    # End enable_metadata_extension method

    def enable_schema_extension(self) -> bool:
        """
        Enable Schema Extension in the GeoPackage.  Short circuit if
        already enabled.
        """
        if self.is_schema_enabled:
            return True
        with self.connection as conn:
            add_schema_extension(conn=conn)
        delattr(self, 'is_schema_enabled')
        return True
    # End enable_schema_extension method

    @property
    def is_metadata_enabled(self) -> bool:
        """
        Is Metadata Extension Enabled
        """
        return has_metadata_extension(self.connection)
    # End is_metadata_enabled property

    @cached_property
    def is_schema_enabled(self) -> bool:
        """
        Is Schema Extension Enabled
        """
        return has_schema_extension(self.connection)
    # End is_schema_enabled property

    @abstractmethod
    def exists(self, table_name: str) -> bool:  # pragma: no cover
        """
        Check if the table exists in the GeoPackage
        """
        pass
    # End exists method

    def create_feature_class(self, name: str, srs: 'SpatialReferenceSystem',
                             shape_type: ShapeType = ShapeType.point,
                             z_enabled: bool = False, m_enabled: bool = False,
                             fields: FIELDS = (), description: str = '',
                             overwrite: bool = False,
                             spatial_index: bool = True,
                             geom_name: str = SHAPE,
                             pk_name: str = FID) -> 'FeatureClass':
        """
        Creates a feature class in the GeoPackage per the options given.
        """
        fields = self._validate_inputs(fields, name, overwrite)
        return FeatureClass.create(
            geopackage=self, name=name, shape_type=shape_type, srs=srs,
            z_enabled=z_enabled, m_enabled=m_enabled, fields=fields,
            description=description, overwrite=overwrite,
            spatial_index=spatial_index, geom_name=geom_name, pk_name=pk_name)
    # End create_feature_class method

    def create_table(self, name: str, fields: FIELDS = (),
                     description: str = '', overwrite: bool = False,
                     pk_name: str = FID) -> 'Table':
        """
        Creates a feature class in the GeoPackage per the options given.
        """
        fields = self._validate_inputs(fields, name, overwrite)
        return Table.create(
            geopackage=self, name=name, fields=fields,
            description=description, overwrite=overwrite, pk_name=pk_name)
    # End create_feature_class method

    @property
    def tables(self) -> dict[str, 'Table']:
        """
        Tables in the GeoPackage
        """
        # noinspection bad-return
        return self._get_table_objects(
            Table, data_type=DataType.attributes)
    # End tables property

    @property
    def feature_classes(self) -> dict[str, 'FeatureClass']:
        """
        Feature Classes in the GeoPackage
        """
        # noinspection bad-return
        return self._get_table_objects(
            FeatureClass, data_type=DataType.features)
    # End feature_classes property

    @property
    def spatial_references(self) -> dict[int, 'SpatialReferenceSystem']:
        """
        Spatial References in the GeoPackage
        """
        cursor = self.connection.execute(SELECT_SPATIAL_REFERENCES)
        references = [SpatialReferenceSystem(*record)
                      for record in cursor.fetchall()]
        return {srs.srs_id: srs for srs in references}
    # End spatial_references property

    @property
    def metadata(self) -> Optional[Metadata]:
        """
        Metadata for the GeoPackage, None if Metadata extension not enabled.
        """
        if not self.is_metadata_enabled:
            return None
        return Metadata(geopackage=self)
    # End metadata property

    @property
    def schema(self) -> Optional[Schema]:
        """
        Schema for the GeoPackage, None if Schema extension not enabled.
        """
        if not self.is_schema_enabled:
            return None
        return Schema(geopackage=self)
    # End schema property

    @staticmethod
    def _build_geopackage(path: str, flavor: GPKGFlavors, ogr_contents: bool,
                          enable_metadata: bool, enable_schema: bool) \
            -> 'Connection':
        """
        Build GeoPackage Structure and Return a Connection
        """
        if flavor == GPKGFlavors.esri:
            defaults = DEFAULT_ESRI_RECS
        else:
            defaults = DEFAULT_EPSG_RECS
        with connect(path, isolation_level='EXCLUSIVE',
                     detect_types=PARSE_DECLTYPES | PARSE_COLNAMES) as conn:
            with Path(__file__).parent.joinpath('geopkg.sql').open() as fin:
                conn.executescript(fin.read())
            conn.executemany(INSERT_GPKG_SRS, defaults)
            if ogr_contents:
                conn.execute(CREATE_OGR_CONTENTS)
            if enable_metadata:
                add_metadata_extension(conn)
            if enable_schema:
                add_schema_extension(conn)
        return conn
    # End _build_geopackage method

    def add_field_properties(self, table_name: str, fields: FIELDS) -> None:
        """
        Add field properties (alias and comment)
        """
        has_alias = [(f, f.alias) for f in fields if f.alias]
        has_comment = [(f, f.comment) for f in fields if f.comment]
        if not has_alias and not has_comment:
            return
        self.enable_schema_extension()
        names = FieldPropertyType.alias, FieldPropertyType.comment
        for prop_name, fields in zip(names, (has_alias, has_comment)):
            for field, value in fields:
                self.schema.set_field_property(
                    table_name, column_name=field.name,
                    prop_name=prop_name, value=value)
    # End add_field_properties method

    def compact(self) -> bool:
        """
        Compact the GeoPackage
        """
        return False
    # End compact method

    def analyze(self) -> bool:
        """
        Analyze the GeoPackage
        """
        return False
    # End analyze method
# End AbstractGeoPackage class


class GeoPackage(AbstractGeoPackage):
    """
    GeoPackage
    """
    def __init__(self, path: Path | str) -> None:
        """
        Initialize the GeoPackage class
        """
        super().__init__(Path(path))
    # End init built-in

    def __repr__(self) -> str:
        """
        String Representation
        """
        return f'GeoPackage(path={self.path!r})'
    # End repr built-in

    def __enter__(self) -> 'GeoPackage':
        """
        Context Manager Enter
        """
        return self
    # End enter built-in

    @property
    def path(self) -> Path:
        """
        Path
        """
        # noinspection bad-return
        return self._path
    # End path property

    def exists(self, table_name: str) -> bool:
        """
        Check if the table exists in the GeoPackage
        """
        if not table_name:
            return False
        if not self.path.is_file():
            return False
        return self._check_table_exists(table_name)
    # End exists method

    @classmethod
    def create(cls, path: Path | str, flavor: GPKGFlavors = GPKGFlavors.esri,
               ogr_contents: bool = False, enable_metadata: bool = False,
               enable_schema: bool = False) -> 'GeoPackage':
        """
        Create a new GeoPackage
        """
        path: Path = Path(path).with_suffix(GPKG_EXT)
        if path.is_file():
            raise ValueError(f'GeoPackage already exists: {path}')
        if not path.parent.is_dir():
            raise ValueError(f'Folder does not exist: {path.parent}')
        cls._build_geopackage(
            path=str(path), flavor=flavor, ogr_contents=ogr_contents,
            enable_metadata=enable_metadata, enable_schema=enable_schema)
        return cls(path)
    # End create method

    def _run_optimize_statement(self, sql: str) -> bool:
        """
        Run Optimize Statement
        """
        try:
            self.connection.commit()
            self.connection.execute(sql)
        except DatabaseError:  # pragma: no cover
            return False
        return True
    # End _run_optimize_statement method

    def compact(self) -> bool:
        """
        Compact the GeoPackage
        """
        return self._run_optimize_statement('VACUUM')
    # End compact method

    def analyze(self) -> bool:
        """
        Analyze the GeoPackage
        """
        return self._run_optimize_statement('ANALYZE main')
    # End analyze method
# End GeoPackage class


class MemoryGeoPackage(AbstractGeoPackage):
    """
    In Memory GeoPackage
    """
    def __init__(self) -> None:
        """
        Initialize the MemoryGeoPackage class
        """
        super().__init__(MEMORY)
    # End init built-in

    def __enter__(self) -> 'MemoryGeoPackage':
        """
        Context Manager Enter
        """
        return self
    # End enter built-in

    # noinspection method-overriding
    @property
    def connection(self) -> Optional['Connection']:
        """
        Connection
        """
        return self._conn

    @connection.setter
    def connection(self, value: 'Connection') -> None:
        self._conn = value
    # End connection property

    @property
    def path(self) -> str:
        """
        Path
        """
        return MEMORY
    # End path property

    def exists(self, table_name: str) -> bool:
        """
        Check if the table exists in the GeoPackage
        """
        if not table_name:
            return False
        if self.path != MEMORY:
            return False
        return self._check_table_exists(table_name)
    # End exists method

    # noinspection unused-parameter
    @classmethod
    def create(cls, path: str = MEMORY, flavor: GPKGFlavors = GPKGFlavors.esri,
               ogr_contents: bool = False, enable_metadata: bool = False,
               enable_schema: bool = False) -> 'MemoryGeoPackage':
        """
        Create a new Memory-based GeoPackage
        """
        conn = cls._build_geopackage(
            path=MEMORY, flavor=flavor, ogr_contents=ogr_contents,
            enable_metadata=enable_metadata, enable_schema=enable_schema)
        gpkg = cls()
        gpkg.connection = conn
        gpkg._register_functions(conn)
        return gpkg
    # End create method
# End MemoryGeoPackage class


class BaseTable:
    """
    Base GeoPackage Table
    """
    def __init__(self, geopackage: GPKG, name: str) -> None:
        """
        Initialize the BaseTable class
        """
        super().__init__()
        self.geopackage: GPKG = geopackage
        self.name: str = name
    # End init built-in

    def __bool__(self) -> bool:
        """
        Boolean
        """
        return self.exists
    # End bool built-in

    def __len__(self) -> int:
        """
        Length
        """
        return self.count
    # End len built-in

    @staticmethod
    def _column_names_types(fields: FIELDS | str) -> str:
        """
        Column Names and Types
        """
        if not fields:
            return ''
        if not isinstance(fields, (list, tuple)):
            fields: list[Field] | list[str] = [fields]
        return f'{COMMA_SPACE}{COMMA_SPACE.join(repr(f) for f in fields)}'
    # End _column_names_types method

    @staticmethod
    def _drop(conn: 'Connection', sql: str, name: str, escaped_name: str,
              geom_name: str, has_ogr: bool, has_meta: bool,
              has_schema: bool) -> None:
        """
        Drop Table from GeoPackage
        """
        conn.executescript(sql.format(name, escaped_name, geom_name))
        if has_ogr:
            conn.execute(DELETE_OGR_CONTENTS, (name,))
        if has_meta:
            conn.execute(DELETE_METADATA_REFERENCE, (name,))
        if has_schema:
            conn.execute(DELETE_DATA_COLUMNS, (name,))
    # End _drop method

    def _rename(self, conn: 'Connection', sql: str, new_name: str,
                escaped_new_name: str, has_ogr: bool) -> None:
        """
        Rename Table or Feature Class
        """
        count = 0
        if has_ogr:
            conn.executescript(REMOVE_OGR.format(self.name))
            count = self.count
        with ForeignKeys(conn):
            conn.executescript(sql.format(
                self.name, self.escaped_name,
                getattr(self, 'geometry_column_name', ''),
                new_name, escaped_new_name))
        if has_ogr:
            add_ogr_contents(
                conn=conn, name=new_name, escaped_name=escaped_new_name)
            conn.execute(UPDATE_GPKG_OGR_CONTENTS, (count, new_name))
        if self.geopackage.is_metadata_enabled:
            conn.execute(RENAME_METADATA_REFERENCE, (new_name, self.name))
        if self.geopackage.is_schema_enabled:
            conn.execute(RENAME_DATA_COLUMNS, (new_name, self.name))
        self.name = new_name
    # End _rename method

    @staticmethod
    def _check_result(cursor: 'Cursor') -> Any:
        """
        Check Result
        """
        if not (result := cursor.fetchone()):  # pragma: no cover
            return None
        if None in result:  # pragma: no cover
            return None
        value, = result
        return value
    # End _check_result method

    def _remove_special(self, fields: list[Field]) -> list[Field]:
        """
        Remove Special Fields
        """
        key_field = self.primary_key_field
        if key_field:
            while key_field in fields:
                fields.remove(key_field)
        return fields
    # End _remove_special method

    def _make_sql_copy_shortcut(self, target: 'BaseTable', where_clause: str,
                                source_geom: str = '', target_geom: str = '') -> str:
        """
        Make Copy INSERT ... SELECT SQL when GeoPackages are the same
        """
        names = [f.escaped_name for f in self._remove_special(self.fields)]
        source_names = target_names = names
        if source_geom:
            source_names = source_geom, *names
        if target_geom:
            target_names = target_geom, *names
        cols = COMMA_SPACE.join(target_names)
        # noinspection SqlNoDataSourceInspection
        sql = f"""INSERT INTO {target.escaped_name}({cols})
                  SELECT {COMMA_SPACE.join(source_names)} 
                  FROM {self.escaped_name}"""
        if where_clause:
            sql = f'{sql} WHERE {where_clause}'
        return f'{sql} ORDER BY {ROWID}'
    # End _make_sql_copy_shortcut method

    def _get_row_id_map(self, target: 'BaseTable', source_ids: list[int]) \
            -> dict[int, int] | None:
        """
        Get a mapping from source row IDs to copied row IDs.
        """
        if not self.geopackage.is_metadata_enabled:
            return None
        sql = f"""SELECT {ROWID} 
                  FROM {target.escaped_name} 
                  ORDER BY {ROWID}"""
        cursor = target.geopackage.connection.execute(sql)
        target_ids = [row_id for row_id, in cursor.fetchall()]
        return dict(zip(source_ids, target_ids))
    # End _get_row_id_map method

    def _validate_fields(self, fields: Field | str | FIELDS | FIELD_NAMES) -> list[Field]:
        """
        Validate Input Fields
        """
        keepers = []
        field_lookup = {f.name.casefold(): f for f in self.fields}
        if not isinstance(fields, (list, tuple)):
            fields = [fields]
        for f in fields:
            if not isinstance(f, (Field, str)):
                # noinspection unreachable-code
                continue
            name = getattr(f, 'name', f).casefold()
            field = field_lookup.get(name)
            if field is None:
                continue
            keepers.append(field)
        return self._remove_special(keepers)
    # End _validate_fields method

    def _execute_select(self, field_names: str, where_clause: str,
                        limit: INT) -> 'Cursor':
        """
        Builds the SELECT statement and Executes, returning a cursor
        """
        # noinspection SqlNoDataSourceInspection
        sql = f"""SELECT {field_names} FROM {self.escaped_name}"""
        if where_clause:
            sql = f"""{sql} WHERE {where_clause}"""
        if limit and limit > 0:
            sql = f"""{sql} LIMIT {limit}"""
        return self.geopackage.connection.execute(sql)
    # End _execute_select method

    def _include_primary(self, fields: list[Field]) -> list[Field]:
        """
        Include Primary Field
        """
        key_field = self.primary_key_field
        if key_field:
            fields = [key_field, *fields]
        return fields
    # End _include_primary method

    @staticmethod
    def _validate_overwrite(geopackage: GPKG, name: str,
                            overwrite: bool) -> None:
        """
        Validate Overwrite
        """
        if not overwrite and geopackage.exists(name):
            raise ValueError(
                f'Table {name} already exists in {geopackage.path}')
    # End _validate_overwrite method

    def _check_index_exists(self, index_name: str) -> bool:
        """
        Check the existence of an index
        """
        cursor = self.geopackage.connection.execute(INDEX_EXISTS, (index_name,))
        return bool(cursor.fetchone())
    # End _check_index_exists method

    @staticmethod
    def _check_same_geopackage(source: GPKG, target: GPKG) -> bool:
        """
        Check if same geopackage
        """
        if not isinstance(source, type(target)):
            return False
        if isinstance(path := source.path, Path):
            if not path.samefile(target.path):
                return False
        return source.connection is target.connection
    # End _check_same_geopackage method

    def _validate_same(self, source: 'BaseTable', target: 'BaseTable') -> None:
        """
        Validate Same Table
        """
        if source.name.casefold() != target.name.casefold():
            return
        if not self._check_same_geopackage(
                source.geopackage, target.geopackage):
            return
        raise ValueError(f'Cannot copy table {source.name} to itself')
    # End _validate_same method

    def delete(self, where_clause: str = '') -> None:
        """
        Delete records
        """
        # noinspection SqlNoDataSourceInspection,SqlWithoutWhere
        sql = f"""DELETE FROM {self.escaped_name}"""
        if where_clause:
            sql = f"""{sql} WHERE {where_clause}"""
        # noinspection bad-context-manager
        with self.geopackage.connection as conn:
            conn.execute(sql)
    # End delete method

    def add_attribute_index(self, name: str, fields: FIELDS | FIELD_NAMES,
                            is_unique: bool = False, is_ascending: bool = True) -> bool:
        """
        Add Attribute Index if it does not already exist
        """
        if self._check_index_exists(name):
            return False
        if not (fields := self._validate_fields(fields)):
            return False
        if is_unique:
            sql = CREATE_UNIQUE_INDEX
        else:
            sql = CREATE_INDEX
        if is_ascending:
            order = ''
        else:
            order = ' DESC'
        field_names = COMMA_SPACE.join(
            f'{f.escaped_name}{order}' for f in fields)
        # noinspection bad-context-manager
        with self.geopackage.connection as conn:
            conn.execute(sql.format(
                escape_name(name), self.escaped_name, field_names))
        return True
    # End add_attribute_index method

    def drop_attribute_index(self, name: str) -> bool:
        """
        Drop Attribute Index
        """
        if not self._check_index_exists(name):
            return False
        # noinspection bad-context-manager
        with self.geopackage.connection as conn:
            conn.execute(DROP_INDEX.format(escape_name(name)))
        return True
    # End drop_attribute_index method

    @property
    def count(self) -> int:
        """
        Number of records
        """
        cursor = self.geopackage.connection.execute(
            SELECT_COUNT.format(self.escaped_name))
        count, = cursor.fetchone()
        return count
    # End count property

    @property
    def escaped_name(self) -> str:
        """
        Escaped Name
        """
        return escape_name(self.name)
    # End escaped_name property

    @property
    def exists(self) -> bool:
        """
        True if the Table exists, False otherwise.
        """
        if not self.geopackage:
            return False
        return self.geopackage.exists(self.name)
    # End exists property

    @property
    def is_empty(self) -> bool:
        """
        True if there are rows in the table / features in the feature class
        """
        cursor = self.geopackage.connection.execute(
            SELECT_HAS_ROWS.format(self.escaped_name))
        result, = cursor.fetchone()
        return not bool(result)
    # End is_empty property

    @cached_property
    def primary_key_field(self) -> Optional[Field]:
        """
        Primary Key Field
        """
        cursor = self.geopackage.connection.execute(
            SELECT_PRIMARY_KEY.format(self.name, FieldType.integer))
        result = cursor.fetchone()
        if not result:  # pragma: no cover
            return None
        return Field(*result,  is_nullable=False)
    # End primary_key_field property

    @property
    def fields(self) -> list[Field]:
        """
        Fields
        """
        fields = []
        cursor = self.geopackage.connection.execute(
            f"""PRAGMA table_info({self.escaped_name})""")
        for _, name, type_, not_nullable, default, _ in cursor.fetchall():
            fields.append(Field(
                name=name, data_type=type_, is_nullable=not bool(not_nullable),
                default=default))
        if self.geopackage.is_schema_enabled:
            cursor = self.geopackage.connection.execute(
                SELECT_TABLE_FIELD_ALIAS_COMMENT, (self.name,))
            lut = {name: (alias, comment)
                   for name, alias, comment in cursor.fetchall()}
            for field in fields:
                field.alias, field.comment = lut.get(field.name, (None, None))
        return fields
    # End fields property

    @property
    def field_names(self) -> list[str]:
        """
        Field Names
        """
        return [f.name for f in self.fields]
    # End field_names property

    def add_fields(self, fields: FIELDS | Field) -> bool:
        """
        Add Fields, requires field objects for full definition, does not
        support overwrite of existing fields.
        """
        if not isinstance(fields, (list, tuple)):
            fields: list[Field] = [fields]
        names = self._get_field_names()
        fields = [f for f in fields if
                  f.name.casefold() not in names and
                  f.escaped_name.casefold() not in names]
        if not fields:
            return False
        # noinspection bad-context-manager
        with self.geopackage.connection as conn:
            for field in fields:
                conn.execute(ADD_COLUMN.format(
                    self.escaped_name, repr(field)))
        self.geopackage.add_field_properties(self.name, fields=fields)
        return True
    # End add_fields method

    def _get_field_names(self) -> set[str]:
        """
        Get Field Names including special fields and Escaped Names
        """
        names = {n.casefold() for n in self.field_names}
        names.update([f.escaped_name.casefold() for f in self.fields])
        return names
    # End _get_field_names method

    def drop_fields(self, fields: FIELDS | FIELD_NAMES) -> bool:
        """
        Drop Fields, can use field objects or field names.  Special fields
        cannot be removed using this method.  Removing fields which participate
        in indexes or foreign keys etc. may raise an exception.
        """
        if not (fields := self._validate_fields(fields)):
            return False
        # noinspection bad-context-manager
        with self.geopackage.connection as conn:
            for field in fields:
                conn.execute(DROP_COLUMN.format(
                    self.escaped_name, field.escaped_name))
        if self.geopackage.is_metadata_enabled:
            for field in fields:
                conn.execute(
                    DELETE_COLUMN_METADATA_REFERENCE, (self.name, field.name))
        if self.geopackage.is_schema_enabled:
            for field in fields:
                conn.execute(
                    DELETE_COLUMN_DATA_COLUMNS, (self.name, field.name))
        return True
    # End drop_fields method

    def rename_field(self, field: Field | str, name: str) -> bool:
        """
        Rename a specified field to a new name, special fields are not renamed.
        """
        if not (fields := self._validate_fields(field)):
            return False
        field: Field
        field, *_ = fields
        new_name = escape_name(str(name))
        names = self._get_field_names()
        if name.casefold() in names or new_name.casefold() in names:
            return False
        # noinspection bad-context-manager
        with self.geopackage.connection as conn:
            conn.execute(RENAME_COLUMN.format(
                self.escaped_name, field.escaped_name, new_name))
        if self.geopackage.is_metadata_enabled:
            conn.execute(RENAME_COLUMN_METADATA_REFERENCE,
                         (new_name, self.name, field.name))
        if self.geopackage.is_schema_enabled:
            conn.execute(RENAME_COLUMN_DATA_COLUMNS,
                         (new_name, self.name, field.name))
        return True
    # End rename_field method

    @cached_property
    def description(self) -> STRING:
        """
        Description
        """
        cursor = self.geopackage.connection.execute(
            SELECT_DESCRIPTION, (self.name,))
        return self._check_result(cursor)
    # End description property

    def analyze(self) -> bool:
        """
        Analyze the GeoPackage
        """
        method = getattr(self.geopackage, '_run_optimize_statement', None)
        if not method:
            return False
        # noinspection calling-non-callable
        return method(f'ANALYZE main.{self.escaped_name}')
    # End analyze method
# End BaseTable class


class Table(BaseTable):
    """
    GeoPackage Table
    """
    def __repr__(self) -> str:
        """
        String Representation
        """
        return f'Table(geopackage={self.geopackage!r}, name={self.name!r})'
    # End repr built-in

    def _make_copy_sql(self, target: 'Table', where_clause: str,
                       include_rowid: bool = False) -> tuple[str, str]:
        """
        Make Copy SQL, INSERT and SELECT statements
        """
        fields = self._remove_special(self.fields)
        columns = COMMA_SPACE.join([f.escaped_name for f in fields])
        # noinspection SqlNoDataSourceInspection
        select_cols = columns
        if include_rowid:
            select_cols = f'{ROWID}{COMMA_SPACE}{columns}'
        select_sql = f"""SELECT {select_cols} FROM {self.escaped_name}"""
        if where_clause:
            select_sql = f"""{select_sql} WHERE {where_clause}"""
        select_sql = f'{select_sql} ORDER BY {ROWID}'
        # noinspection SqlNoDataSourceInspection
        insert_sql = f"""INSERT INTO {target.escaped_name}({columns}) 
                         VALUES ({COMMA_SPACE.join('?' * len(fields))})"""
        return insert_sql, select_sql
    # End _make_copy_sql method

    @classmethod
    def create(cls, geopackage: GPKG, name: str, fields: FIELDS,
               description: STRING = '', overwrite: bool = False,
               pk_name: str = FID, **kwargs) -> 'Table':
        """
        Create a regular non-spatial table in the geopackage
        """
        cls._validate_overwrite(geopackage, name=name, overwrite=overwrite)
        cols = cls._column_names_types(fields)
        # noinspection bad-context-manager
        with geopackage.connection as conn:
            escaped_name = escape_name(name)
            pk_name = check_primary_name(pk_name)
            has_ogr = has_ogr_contents(conn)
            if overwrite:
                cls._drop(
                    conn=conn, sql=REMOVE_TABLE, geom_name='', name=name,
                    escaped_name=escaped_name, has_ogr=has_ogr,
                    has_meta=geopackage.is_metadata_enabled,
                    has_schema=geopackage.is_schema_enabled)
            conn.execute(CREATE_TABLE.format(
                name=escaped_name, pk_name=pk_name, other_fields=cols))
            conn.execute(INSERT_GPKG_CONTENTS_SHORT, (
                name, DataType.attributes, name, description, now(), None))
            if has_ogr:
                add_ogr_contents(conn, name=name, escaped_name=escaped_name)
            if kwargs.get(ADD_PROPERTIES, True):
                geopackage.add_field_properties(name, fields=fields)
        return cls(geopackage=geopackage, name=name)
    # End create method

    def drop(self) -> None:
        """
        Drop table from GeoPackage
        """
        # noinspection bad-context-manager
        with self.geopackage.connection as conn:
            self._drop(
                conn=conn, sql=REMOVE_TABLE, geom_name='', name=self.name,
                escaped_name=self.escaped_name, has_ogr=has_ogr_contents(conn),
                has_meta=self.geopackage.is_metadata_enabled,
                has_schema=self.geopackage.is_schema_enabled)
    # End drop method

    def rename(self, name: str) -> None:
        """
        Rename Table
        """
        self._validate_overwrite(self.geopackage, name=name, overwrite=False)
        # noinspection bad-context-manager
        with self.geopackage.connection as conn:
            self._rename(
                conn=conn, sql=RENAME_TABLE, new_name=name,
                escaped_new_name=escape_name(name),
                has_ogr=has_ogr_contents(conn))
    # End rename method

    def copy(self, name: str, description: str = '',
             where_clause: str = '', overwrite: bool = False,
             geopackage: Optional[GPKG] = None, **kwargs) -> 'Table':
        """
        Copy the structure and content of a table.  Create a new table or
        overwrite an existing.  Use a where clause to limit the records.
        Output table can be in a different geopackage.
        """
        if not geopackage:
            geopackage: GPKG = self.geopackage
        self._validate_same(source=self, target=Table(geopackage, name=name))
        self._validate_overwrite(geopackage, name=name, overwrite=overwrite)
        kwargs[ADD_PROPERTIES] = False
        target = self.create(
            geopackage=geopackage, name=name,
            fields=self._remove_special(self.fields),
            description=description or self.description,
            overwrite=overwrite, **kwargs)
        source_ids = []
        include_rowid = self.geopackage.is_metadata_enabled
        if (self._check_same_geopackage(self.geopackage, target.geopackage)
                and not include_rowid):
            insert_select_sql = self._make_sql_copy_shortcut(
                target=target, where_clause=where_clause)
            # noinspection bad-context-manager
            with target.geopackage.connection as conn:
                conn.execute(insert_select_sql)
        else:
            insert_sql, select_sql = self._make_copy_sql(
                target, where_clause, include_rowid=include_rowid)
            cursor = self.geopackage.connection.execute(select_sql)
            # noinspection bad-context-manager
            with target.geopackage.connection as conn:
                while records := cursor.fetchmany(FETCH_SIZE):
                    if include_rowid:
                        source_ids.extend([id_ for id_, *_ in records])
                        records = [record for _, *record in records]
                    conn.executemany(insert_sql, records)
        row_id_map = self._get_row_id_map(target, source_ids)
        copy_metadata(self, target, row_id_map=row_id_map)
        copy_schema(self, target)
        return target
    # End copy method

    def select(self, fields: FIELDS | FIELD_NAMES | Field | str = (),
               where_clause: str = '', include_primary: bool = False,
               limit: INT = None) -> 'Cursor':
        """
        Builds a SELECT statement from fields, where clause, and options.
        Returns a cursor for the SELECT statement.

        The fail-over SELECT statement will return ROWID, this happens when
        no (valid) fields / field names provided and no primary key included
        or there is no primary key.
        """
        fields: list[Field] = self._validate_fields(fields)
        if include_primary:
            fields = self._include_primary(fields)
        if not fields:
            field_names = ROWID
        else:
            field_names = COMMA_SPACE.join(f.escaped_name for f in fields)
        return self._execute_select(
            field_names=field_names, where_clause=where_clause, limit=limit)
    # End select method
# End Table class


class FeatureClass(BaseTable):
    """
    GeoPackage Feature Class
    """
    def __repr__(self) -> str:
        """
        String Representation
        """
        return (f'FeatureClass(geopackage={self.geopackage!r}, '
                f'name={self.name!r})')
    # End repr built-in

    @staticmethod
    def _find_geometry_column_name(geopackage: GPKG, name: str) -> str:
        """
        Find Geometry Column Name for an Existing Feature Class
        """
        sans_case = {k.casefold(): v
                     for k, v in geopackage.feature_classes.items()}
        existing = sans_case.get(name.casefold())
        if existing is None:  # pragma: no cover
            return ''
        return existing.geometry_column_name
    # End _find_geometry_column_name method

    @property
    def _spatial_index_name(self) -> str:
        """
        Spatial Index Name
        """
        return f'rtree_{self.name}_{self.geometry_column_name}'
    # End _spatial_index_name property

    def _remove_special(self, fields: list[Field]) -> list[Field]:
        """
        Remove Special Fields
        """
        fields = super()._remove_special(fields)
        geom_name = (self.geometry_column_name or '').casefold()
        if geom_name:
            fields = [f for f in fields if f.name.casefold() != geom_name]
        return fields
    # End _remove_special method

    def _make_copy_sql(self, target: 'FeatureClass', where_clause: str,
                       include_rowid: bool = False) -> tuple[str, str]:
        """
        Make Copy SQL, INSERT and SELECT statements
        """
        target_geom = target.geometry_column_name
        source_geom = f'{self.geometry_column_name} "[{self.geometry_type}]"'
        fields = self._remove_special(self.fields)
        columns = COMMA_SPACE.join([f.escaped_name for f in fields])
        if include_rowid:
            row_id = f'{ROWID}{COMMA_SPACE}'
        else:
            row_id = ''
        if columns:
            # noinspection SqlNoDataSourceInspection
            select_sql = f"""SELECT {row_id}{source_geom}{COMMA_SPACE}{columns}
                             FROM {self.escaped_name}"""
            # noinspection SqlNoDataSourceInspection
            insert_sql = f"""
                INSERT INTO {target.escaped_name}({target_geom}{COMMA_SPACE}{columns}) 
                VALUES ({COMMA_SPACE.join('?' * (len(fields) + 1))})"""
        else:
            # noinspection SqlNoDataSourceInspection
            select_sql = f"""SELECT {row_id}{source_geom} FROM {self.escaped_name}"""
            # noinspection SqlNoDataSourceInspection
            insert_sql = f"""INSERT INTO {target.escaped_name}({target_geom}) 
                             VALUES (?)"""
        if where_clause:
            select_sql = f"""{select_sql} WHERE {where_clause}"""
        return insert_sql, f'{select_sql} ORDER BY {ROWID}'
    # End _make_copy_sql method

    def _shared_create(self, name: str, description: str = '',
                       where_clause: str = '', overwrite: bool = False,
                       geopackage: Optional[GPKG] = None,
                       geom_name: STRING = None, pk_name: STRING = None,
                       include_rowid: bool = False,
                       **kwargs) -> tuple[str, str, 'FeatureClass']:
        """
        Shared Steps for Creating a Feature Class during Copy / Explode
        """
        if not geopackage:
            geopackage: GPKG = self.geopackage
        self._validate_same(
            source=self, target=FeatureClass(geopackage, name=name))
        self._validate_overwrite(geopackage, name=name, overwrite=overwrite)
        kwargs[ADD_PROPERTIES] = False
        # noinspection bad-argument-type
        target = self.create(
            geopackage=geopackage, name=name,
            shape_type=kwargs.pop(SHAPE_TYPE, self.shape_type),
            srs=kwargs.pop(SRS, self.spatial_reference_system),
            fields=self._remove_special(self.fields),
            description=description or self.description, overwrite=overwrite,
            z_enabled=self.has_z, m_enabled=self.has_m, spatial_index=False,
            geom_name=geom_name or self.geometry_column_name,
            pk_name=pk_name or self.primary_key_field.name, **kwargs)
        insert_sql, select_sql = self._make_copy_sql(
            target, where_clause, include_rowid=include_rowid)
        return insert_sql, select_sql, target
    # End _shared_create method

    def _update_srs_id(self, features: list, srs_id: int, parts: bool) -> None:
        """
        Update the spatial reference system id of geometries if needed.
        """
        if srs_id == self.spatial_reference_system.srs_id:
            return
        if parts and self.is_multi_part:
            for geoms, *_ in features:
                geoms.srs_id = srs_id
                for geom in geoms:
                    geom.srs_id = srs_id
        else:
            for geom, *_ in features:
                geom.srs_id = srs_id
    # End _update_srs_id method

    def _add_remove_spatial_index(self, func: Callable) -> bool:
        """
        Add or Remove Spatial Index
        """
        # noinspection bad-context-manager
        with self.geopackage.connection as conn:
            func(conn=conn, feature_class=self)
        delattr(self, 'has_spatial_index')
        return True
    # End _add_remove_spatial_index method

    def add_spatial_index(self) -> bool:
        """
        Add Spatial Index if it does not already exist
        """
        if self.has_spatial_index:
            return False
        return self._add_remove_spatial_index(add_spatial_index)
    # End add_spatial_index method

    def drop_spatial_index(self) -> bool:
        """
        Drop Spatial Index
        """
        if not self.has_spatial_index:
            return False
        return self._add_remove_spatial_index(drop_spatial_index)
    # End drop_spatial_index method

    @classmethod
    def create(cls, geopackage: GPKG, name: str, shape_type: ShapeType,
               srs: 'SpatialReferenceSystem', z_enabled: bool = False,
               m_enabled: bool = False, fields: FIELDS = (),
               description: str = '', overwrite: bool = False,
               spatial_index: bool = True, geom_name: str = SHAPE,
               pk_name: str = FID, **kwargs) -> 'FeatureClass':
        """
        Create Feature Class
        """
        cls._validate_overwrite(geopackage, name=name, overwrite=overwrite)
        cols = cls._column_names_types(fields)
        # noinspection bad-context-manager
        with geopackage.connection as conn:
            escaped_name = escape_name(name)
            geom_name = check_geometry_name(geom_name)
            pk_name = check_primary_name(pk_name)
            has_ogr = has_ogr_contents(conn)
            if overwrite:
                current_name = cls._find_geometry_column_name(geopackage, name)
                cls._drop(
                    conn=conn, sql=REMOVE_FEATURE_CLASS, name=name,
                    escaped_name=escaped_name, geom_name=current_name,
                    has_ogr=has_ogr, has_meta=geopackage.is_metadata_enabled,
                    has_schema=geopackage.is_schema_enabled)
            conn.execute(CREATE_FEATURE_TABLE.format(
                name=escaped_name, pk_name=pk_name, geom_name=geom_name,
                feature_type=shape_type, other_fields=cols))
            if not geopackage.check_srs_exists(srs.srs_id):
                conn.execute(INSERT_GPKG_SRS, srs.as_record())
            conn.execute(INSERT_GPKG_CONTENTS_SHORT, (
                name, DataType.features, name, description, now(), srs.srs_id))
            conn.execute(INSERT_GPKG_GEOM_COL,
                         (name, geom_name, shape_type, srs.srs_id,
                          int(z_enabled), int(m_enabled)))
            if has_ogr:
                add_ogr_contents(conn, name=name, escaped_name=escaped_name)
            feature_class = cls(geopackage=geopackage, name=name)
            if spatial_index:
                add_spatial_index(conn=conn, feature_class=feature_class)
            if kwargs.get(ADD_PROPERTIES, True):
                geopackage.add_field_properties(name, fields=fields)
        return feature_class
    # End create method

    def drop(self) -> None:
        """
        Drop feature class from GeoPackage
        """
        # noinspection bad-context-manager
        with self.geopackage.connection as conn:
            self._drop(
                conn=conn, sql=REMOVE_FEATURE_CLASS,
                geom_name=self.geometry_column_name, name=self.name,
                escaped_name=self.escaped_name, has_ogr=has_ogr_contents(conn),
                has_meta=self.geopackage.is_metadata_enabled,
                has_schema=self.geopackage.is_schema_enabled)
    # End drop method

    def rename(self, name: str) -> None:
        """
        Rename Feature Class
        """
        self._validate_overwrite(self.geopackage, name=name, overwrite=False)
        # noinspection bad-context-manager
        with self.geopackage.connection as conn:
            has_index = self.has_spatial_index
            self._rename(
                conn=conn, sql=RENAME_FEATURE_CLASS, new_name=name,
                escaped_new_name=escape_name(name),
                has_ogr=has_ogr_contents(conn))
            if has_index:
                self.add_spatial_index()
    # End rename method

    @cached_property
    def _geometry_definition(self) -> tuple[str, bool, bool, str]:
        """
        Geometry Definition
        """
        cursor = self.geopackage.connection.execute(
            SELECT_GEOMETRY_DEFINITION, (self.name,))
        result = cursor.fetchone()
        if not result:  # pragma: no cover
            return '', False, False, ''
        geom_name, has_z, has_m, geom_type = result
        return geom_name, bool(has_z), bool(has_m), geom_type
    # End _geometry_definition property

    @property
    def geometry_column_name(self) -> str:
        """
        Geometry Column Name
        """
        return self._geometry_definition[0]
    # End geometry_column_name property

    @property
    def geometry_type(self) -> str:
        """
        Geometry Type
        """
        return self._geometry_definition[3]
    # End geometry_type property

    @property
    def shape_type(self) -> ShapeType:
        """
        Shape Type
        """
        return ShapeType(self.geometry_type.upper().rstrip('ZM'))
    # End shape_type property

    @property
    def is_multi_part(self) -> bool:
        """
        Is Multi Part Geometry
        """
        return self.shape_type in {
            ShapeType.multi_point, ShapeType.multi_linestring,
            ShapeType.multi_polygon}
    # End is_multi_part property
    is_multipart = is_multi_part

    @cached_property
    def spatial_reference_system(self) -> 'SpatialReferenceSystem':
        """
        Spatial Reference System
        """
        cursor = self.geopackage.connection.execute(SELECT_SRS, (self.name,))
        return SpatialReferenceSystem(*cursor.fetchone())
    # End spatial_reference_system property

    @property
    def has_z(self) -> bool:
        """
        Has Z
        """
        return self._geometry_definition[1]
    # End has_z property

    @property
    def has_m(self) -> bool:
        """
        Has M
        """
        return self._geometry_definition[2]
    # End has_m property

    @property
    def spatial_index_name(self) -> STRING:
        """
        Spatial Index Name (escaped) if present, None otherwise
        """
        if not self.has_spatial_index:
            return None
        return escape_name(self._spatial_index_name)
    # End spatial_index_name property

    @cached_property
    def has_spatial_index(self) -> bool:
        """
        Has Spatial Index
        """
        cursor = self.geopackage.connection.execute(
            TABLE_EXISTS, (self._spatial_index_name,))
        return bool(cursor.fetchone())
    # End has_spatial_index property

    @property
    def extent(self) -> tuple[float, float, float, float]:
        """
        Extent property
        """
        empty = nan, nan, nan, nan
        cursor = self.geopackage.connection.execute(SELECT_EXTENT, (self.name,))
        result = cursor.fetchone()
        if not result:
            return empty
        if None in result:
            return empty
        return result

    @extent.setter
    def extent(self, value: tuple[float, float, float, float]) -> None:
        if not isinstance(value, (tuple, list)):  # pragma: nocover
            raise ValueError('Please supply a tuple or list of values')
        if not len(value) == 4:  # pragma: nocover
            raise ValueError('The tuple/list of values must have four values')
        value = [None if v is None or isnan(v) else v for v in value]
        # noinspection bad-context-manager
        with self.geopackage.connection as conn:
            conn.execute(UPDATE_EXTENT, tuple([*value, self.name]))
    # End extent property

    def copy(self, name: str, description: str = '', where_clause: str = '',
             overwrite: bool = False, geopackage: Optional[GPKG] = None,
             geom_name: STRING = None, pk_name: STRING = None,
             **kwargs) -> 'FeatureClass':
        """
        Copy the structure and content of a feature class.  Create a new
        feature class or overwrite an existing.  Use a where clause to limit
        the features.  Output feature class can be in a different geopackage.

        When a feature class has a custom SRS and copying from one geopackage
        to another geopackage there is a possibility that the embedded SRS ID
        of the geometry will be incorrect in the target geopackage.
        """
        include_rowid = self.geopackage.is_metadata_enabled
        insert_sql, select_sql, target = self._shared_create(
            name=name, description=description, where_clause=where_clause,
            overwrite=overwrite, geopackage=geopackage, geom_name=geom_name,
            pk_name=pk_name, include_rowid=include_rowid, **kwargs)
        source_ids = []
        same_geopackage = self._check_same_geopackage(
            self.geopackage, target.geopackage)
        same_srs = (self.spatial_reference_system.srs_id ==
                    target.spatial_reference_system.srs_id)
        if same_geopackage and same_srs and not include_rowid:
            insert_select_sql = self._make_sql_copy_shortcut(
                target=target, where_clause=where_clause,
                source_geom=self.geometry_column_name,
                target_geom=target.geometry_column_name)
            # noinspection bad-context-manager
            with target.geopackage.connection as conn:
                conn.execute(insert_select_sql)
                target.extent = get_extent(target)
        else:
            cursor = self.geopackage.connection.execute(select_sql)
            # noinspection bad-context-manager
            with (target.geopackage.connection as conn,
                  ExecuteMany(connection=conn, table=target) as executor):
                srs_id = target.spatial_reference_system.srs_id
                while features := cursor.fetchmany(FETCH_SIZE):
                    if include_rowid:
                        source_ids.extend([id_ for id_, *_ in features])
                        features = [feature for _, *feature in features]
                    self._update_srs_id(features, srs_id=srs_id, parts=False)
                    executor(sql=insert_sql, data=features)
                target.extent = get_extent(target)
        if self.has_spatial_index:
            target.add_spatial_index()
        row_id_map = self._get_row_id_map(target, source_ids)
        copy_metadata(self, target, row_id_map=row_id_map)
        copy_schema(self, target)
        return target
    # End copy method

    def explode(self, name: str, overwrite: bool = False,
                geopackage: Optional[GPKG] = None, **kwargs) -> 'FeatureClass':
        """
        Explode a feature class containing MultiPart geometry in a new feature
        class in the same or a different GeoPackage.  If the feature class
        does not contain MultiPart geometry, then a copy of the feature
        class is made.

        When a feature class has a custom SRS and copying / exploding from one
        geopackage to another geopackage there is a possibility that the
        embedded SRS ID of the geometry will be incorrect in the
        target geopackage.
        """
        if not self.is_multi_part:
            return self.copy(
                name, overwrite=overwrite, geopackage=geopackage, **kwargs)
        kwargs[SHAPE_TYPE] = ShapeType(self.shape_type.replace(MULTI, ''))
        insert_sql, select_sql, target = self._shared_create(
            name=name, overwrite=overwrite, geopackage=geopackage, **kwargs)
        cursor = self.geopackage.connection.execute(select_sql)
        # noinspection bad-context-manager
        with (target.geopackage.connection as conn,
              ExecuteMany(connection=conn, table=target) as executor):
            srs_id = target.spatial_reference_system.srs_id
            while features := cursor.fetchmany(FETCH_SIZE):
                self._update_srs_id(features, srs_id=srs_id, parts=True)
                rows = []
                for geoms, *values in features:
                    rows.extend((geom, *values) for geom in geoms)
                executor(sql=insert_sql, data=rows)
            target.extent = self.extent
        if self.has_spatial_index:
            target.add_spatial_index()
        copy_metadata(self, target, exclude_row=True)
        copy_schema(self, target)
        return target
    # End explode method

    def select(self, fields: FIELDS | FIELD_NAMES | Field | str = (),
               where_clause: str = '', include_geometry: bool = True,
               include_primary: bool = False, limit: INT = None,
               geometry_option: GeometryOption = GeometryOption.fudgeo,
               on_invalid: OnInvalid = OnInvalid.raise_) -> 'Cursor':
        """
        Builds a SELECT statement from fields, where clause, and options.
        Returns a cursor for the SELECT statement.

        The fail-over SELECT statement will return ROWID, this happens when
        no (valid) fields / field names provided, no primary key included
        or there is no primary key, and no geometry included.
        """
        fields: list[Field] = self._validate_fields(fields)
        if include_primary:
            fields = self._include_primary(fields)
        field_names = COMMA_SPACE.join(f.escaped_name for f in fields)
        if include_geometry:
            geom_type = self.geometry_type
            if geometry_option == GeometryOption.shapely:
                if HAS_SHAPELY_ZM_SUPPORT:
                    geom_type = f'{SHAPELY}{geom_type}{on_invalid.title()}'
            elif geometry_option == GeometryOption.wkb:
                geom_type = f'{WKB}{geom_type}'
            geom = f'{self.geometry_column_name} "[{geom_type}]"'
            if field_names:
                field_names = f'{geom}{COMMA_SPACE}{field_names}'
            else:
                field_names = geom
        if not field_names:
            field_names = ROWID
        return self._execute_select(
            field_names=field_names, where_clause=where_clause, limit=limit)
    # End select method
# End FeatureClass class


class SpatialReferenceSystem:
    """
    Spatial Reference System
    """
    def __init__(self, name: str, organization: str, org_coord_sys_id: int,
                 definition: str, description: str = '',
                 srs_id: INT = None) -> None:
        """
        Initialize the SpatialReferenceSystem class
        """
        super().__init__()
        self.name: str = name
        self.organization: str = organization
        self.org_coord_sys_id: int = org_coord_sys_id
        if srs_id is None:
            srs_id: int = org_coord_sys_id
        self._srs_id: int = srs_id
        self.definition: str = definition
        self.description: str = description
    # End init built-in

    def __eq__(self, other: Any) -> bool:
        """
        Equals
        """
        if not isinstance(other, SpatialReferenceSystem):  # pragma: no cover
            return NotImplemented
        getter = itemgetter(*(1, 2, 3, 4))
        return getter(self.as_record()) == getter(other.as_record())
    # End eq built-in

    @property
    def srs_id(self) -> int:
        """
        Spatial Reference System ID
        """
        return self._srs_id

    @srs_id.setter
    def srs_id(self, value: int) -> None:
        self._srs_id = value
    # End srs_id property

    def as_record(self) -> tuple[str, int, str, int, str, str]:
        """
        Record of the Spatial Reference System
        """
        return (self.name, self.srs_id, self.organization,
                self.org_coord_sys_id, self.definition, self.description)
    # End as_record method
# End SpatialReferenceSystem class


if __name__ == '__main__':  # pragma: no cover
    pass
