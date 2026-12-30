# -*- coding: utf-8 -*-
"""
Metadata Extension
"""


from abc import ABCMeta, abstractmethod
from datetime import datetime
from typing import TYPE_CHECKING

from fudgeo.alias import (
    DATE, GPKG, INT, REFERENCE, REFERENCES, REFERENCE_ITERABLE,
    REFERENCE_RECORD, TABLE)
from fudgeo.constant import TABLE_NAME
from fudgeo.enumeration import MetadataReferenceScope, MetadataScope
from fudgeo.extension.util import add_extensions, has_table_checker
from fudgeo.sql import (
    CREATE_METADATA, CREATE_METADATA_REFERENCE, HAS_METADATA, INSERT_EXTENSION,
    INSERT_METADATA, INSERT_METADATA_REFERENCE, METADATA_RECORDS,
    SELECT_MAX_METADATA_ID, SELECT_METADATA,
    SELECT_METADATA_REFERENCE_BY_TABLE_NAME, SELECT_TABLE_METADATA_ID)


if TYPE_CHECKING:  # pragma: no cover
    from sqlite3 import Connection


class AbstractReference(metaclass=ABCMeta):
    """
    Abstract Reference
    """
    def __init__(self, scope: MetadataReferenceScope, file_id: int,
                 parent_id: INT = None, timestamp: DATE = None) -> None:
        """
        Initialize the AbstractReference class
        """
        super().__init__()
        self._scope: MetadataReferenceScope = scope
        self._file_id: int = file_id
        self._parent_id: INT = parent_id
        self._timestamp: datetime = timestamp or datetime.now()
    # End init built-in

    @property
    def file_id(self) -> int:
        """
        File ID
        """
        return self._file_id

    @file_id.setter
    def file_id(self, value: int) -> None:
        self._file_id = value
    # End file_id property

    @property
    def parent_id(self) -> INT:
        """
        Parent ID
        """
        return self._parent_id

    @parent_id.setter
    def parent_id(self, value: INT) -> None:
        self._parent_id = value
    # End parent_id property

    @abstractmethod
    def as_record(self) -> REFERENCE_RECORD:  # pragma: no cover
        """
        As Record
        """
        pass
    # End as_record method

    @abstractmethod
    def validate(self, geopackage: GPKG) -> None:  # pragma: no cover
        """
        Validate
        """
        pass
    # End validate method
# End AbstractReference class


class AbstractTableReference(AbstractReference):
    """
    Abstract Table Reference
    """
    def __init__(self, scope: MetadataReferenceScope, table_name: str,
                 file_id: int, parent_id: INT = None,
                 timestamp: DATE = None) -> None:
        """
        Initialize the AbstractTableReference class
        """
        super().__init__(
            scope=scope, file_id=file_id, parent_id=parent_id,
            timestamp=timestamp)
        self._table_name: str = table_name
    # End init built-in

    @property
    def table_name(self) -> str:
        """
        Table Name
        """
        return self._table_name

    @table_name.setter
    def table_name(self, value: str) -> None:
        self._table_name = value
    # End table_name property

    @abstractmethod
    def as_record(self) -> REFERENCE_RECORD:  # pragma: no cover
        """
        As Record
        """
        pass
    # End as_record method

    def _validate_table_name(self, geopackage: GPKG) -> TABLE:
        """
        Validate Table Name
        """
        table_name = self.table_name
        table = geopackage.feature_classes.get(
            table_name, geopackage.tables.get(table_name))
        if table is None:
            raise ValueError(
                f'table name "{table_name}" not found in {geopackage!r}')
        return table
    # End _validate_table_name method

    @staticmethod
    def _validate_column_name(name: str, table: TABLE) -> None:
        """
        Validate Column Name
        """
        if name not in table.field_names:
            raise ValueError(
                f'column name "{name}" not found in table "{table.name}"')
    # End _validate_column_name method

    @staticmethod
    def _validate_row_id(row_id: int, table: TABLE) -> None:
        """
        Validate Row ID
        """
        # noinspection SqlNoDataSourceInspection
        cursor = table.geopackage.connection.execute(f"""
            SELECT COUNT(1) AS C 
            FROM {table.escaped_name} 
            WHERE ROWID = {row_id}
        """)
        count, = cursor.fetchone()
        if not count:
            raise ValueError(
                f'row id {row_id} does not exist in table "{table.name}"')
    # End _validate_row_id method

    def validate(self, geopackage: GPKG) -> None:
        """
        Validate
        """
        self._validate_table_name(geopackage)
    # End validate method
# End AbstractTableReference class


class AbstractColumnReference(AbstractTableReference):
    """
    Abstract Column Reference
    """
    def __init__(self, scope: MetadataReferenceScope, table_name: str,
                 column_name: str, file_id: int, parent_id: INT = None,
                 timestamp: DATE = None) -> None:
        """
        Initialize the AbstractTableReference class
        """
        super().__init__(
            scope=scope, table_name=table_name, file_id=file_id,
            parent_id=parent_id, timestamp=timestamp)
        self._column_name: str = column_name
    # End init built-in

    @abstractmethod
    def as_record(self) -> REFERENCE_RECORD:  # pragma: no cover
        """
        As Record
        """
        pass
    # End as_record method

    def validate(self, geopackage: GPKG) -> None:
        """
        Validate
        """
        self._validate_column_name(
            self._column_name, self._validate_table_name(geopackage))
    # End validate method
# End AbstractColumnReference class


class GeoPackageReference(AbstractReference):
    """
    GeoPackage Reference
    """
    def __init__(self, file_id: int, parent_id: INT = None,
                 timestamp: DATE = None) -> None:
        """
        Initialize the GeoPackageReference class
        """
        super().__init__(
            scope=MetadataReferenceScope.geopackage, file_id=file_id,
            parent_id=parent_id, timestamp=timestamp)
    # End init built-in

    def as_record(self) -> REFERENCE_RECORD:
        """
        As Record
        """
        return (self._scope, None, None, None, self._timestamp,
                self.file_id, self.parent_id)
    # End as_record method

    def validate(self, geopackage: GPKG) -> None:
        """
        Validate, just pass for GeoPackage
        """
        pass
    # End validate method
# End GeoPackageReference class


class TableReference(AbstractTableReference):
    """
    Table Reference
    """
    def __init__(self, table_name: str, file_id: int, parent_id: INT = None,
                 timestamp: DATE = None) -> None:
        """
        Initialize the TableReference class
        """
        super().__init__(
            scope=MetadataReferenceScope.table, table_name=table_name,
            file_id=file_id, parent_id=parent_id, timestamp=timestamp)
    # End init built-in

    def as_record(self) -> REFERENCE_RECORD:
        """
        As Record
        """
        return (self._scope, self.table_name, None, None, self._timestamp,
                self.file_id, self.parent_id)
    # End as_record method
# End TableReference class


class ColumnReference(AbstractColumnReference):
    """
    Column Reference
    """
    def __init__(self, table_name: str, column_name: str, file_id: int,
                 parent_id: INT = None, timestamp: DATE = None) -> None:
        """
        Initialize the ColumnReference class
        """
        super().__init__(
            scope=MetadataReferenceScope.column, table_name=table_name,
            column_name=column_name, file_id=file_id, parent_id=parent_id,
            timestamp=timestamp)
    # End init built-in

    def as_record(self) -> REFERENCE_RECORD:
        """
        As Record
        """
        return (self._scope, self.table_name, self._column_name, None,
                self._timestamp, self.file_id, self.parent_id)
    # End as_record method
# End ColumnReference class


class RowReference(AbstractTableReference):
    """
    Row Reference
    """
    def __init__(self, table_name: str, row_id: int, file_id: int,
                 parent_id: INT = None, timestamp: DATE = None) -> None:
        """
        Initialize the RowReference class
        """
        super().__init__(
            scope=MetadataReferenceScope.row, table_name=table_name,
            file_id=file_id, parent_id=parent_id, timestamp=timestamp)
        self._row_id: int = row_id
    # End init built-in

    @property
    def row_id(self) -> int:
        """
        Row ID
        """
        return self._row_id

    @row_id.setter
    def row_id(self, value: int) -> None:
        self._row_id = value
    # End row_id property

    def as_record(self) -> REFERENCE_RECORD:
        """
        As Record
        """
        return (self._scope, self.table_name, None, self._row_id,
                self._timestamp, self.file_id, self.parent_id)
    # End as_record method

    def validate(self, geopackage: GPKG) -> None:
        """
        Validate
        """
        self._validate_row_id(
            self._row_id, self._validate_table_name(geopackage))
    # End validate method
# End RowReference class


class RowColumnReference(AbstractColumnReference):
    """
    Row/Column Reference
    """
    def __init__(self, table_name: str, column_name: str, row_id: int,
                 file_id: int, parent_id: INT = None,
                 timestamp: DATE = None) -> None:
        """
        Initialize the RowColumnReference class
        """
        super().__init__(scope=MetadataReferenceScope.row_col,
                         table_name=table_name, column_name=column_name,
                         file_id=file_id, parent_id=parent_id,
                         timestamp=timestamp)
        self._row_id: int = row_id
    # End init built-in

    @property
    def row_id(self) -> int:
        """
        Row ID
        """
        return self._row_id

    @row_id.setter
    def row_id(self, value: int) -> None:
        self._row_id = value
    # End row_id property

    def as_record(self) -> REFERENCE_RECORD:
        """
        As Record
        """
        return (self._scope, self.table_name, self._column_name, self._row_id,
                self._timestamp, self.file_id, self.parent_id)
    # End as_record method

    def validate(self, geopackage: GPKG) -> None:
        """
        Validate
        """
        table = self._validate_table_name(geopackage)
        self._validate_column_name(self._column_name, table)
        self._validate_row_id(self._row_id, table)
    # End validate method
# End RowColumnReference class


class MetadataRecord:
    """
    Metadata Record
    """
    def __init__(self, id_: int, uri: str,
                 scope: MetadataScope = MetadataScope.dataset,
                 metadata: str = '', mime_type: str = 'text/xml') -> None:
        """
        Initialize the MetadataRecord class
        """
        super().__init__()
        self._id: int = id_
        self._uri: str = uri
        self._scope: MetadataScope = scope
        self._metadata: str = metadata
        self._mime_type: str = mime_type
    # End init built-in

    @property
    def id(self) -> int:
        """
        Identifier
        """
        return self._id
    # End id property

    def as_record(self) -> tuple[int, str, MetadataScope, str, str]:
        """
        As Record
        """
        return self._id, self._uri, self._scope, self._metadata, self._mime_type
    # End as_record method
# End MetadataRecord class


class Metadata:
    """
    Metadata
    """
    def __init__(self, geopackage: GPKG) -> None:
        """
        Initialize the Metadata class
        """
        super().__init__()
        self._geopackage: GPKG = geopackage
    # End init built-in

    def add_metadata(self, uri: str,
                     scope: MetadataScope = MetadataScope.dataset,
                     metadata: str = '', mime_type: str = 'text/xml') -> INT:
        """
        Add Metadata to the GeoPackage if the metadata extension enabled.
        """
        if not self._geopackage.is_metadata_enabled:
            return None
        # noinspection bad-context-manager
        with self._geopackage.connection as conn:
            conn.execute(INSERT_METADATA, (scope, uri, mime_type, metadata))
        cursor = conn.execute(SELECT_MAX_METADATA_ID)
        id_, = cursor.fetchone()
        return id_
    # End add_metadata method

    def add_references(self, references: REFERENCES) -> None:
        """
        Add Metadata References if metadata extension enabled.
        """
        if not self._geopackage.is_metadata_enabled:
            return
        if isinstance(references, AbstractReference):
            references = references,
        records = []
        for reference in references:
            reference.validate(self._geopackage)
            records.append(reference.as_record())
        # noinspection bad-context-manager
        with self._geopackage.connection as conn:
            conn.executemany(INSERT_METADATA_REFERENCE, records)
    # End add_references method
# End Metadata class


def copy_metadata(source: TABLE, target: TABLE, exclude_row: bool = False,
                  row_id_map: dict[int, int] | None = None) -> None:
    """
    Copy Metadata for a Table or Feature Class
    """
    if not source.geopackage.is_metadata_enabled:
        return
    # noinspection protected-member
    is_same = source._check_same_geopackage(
        source.geopackage, target.geopackage)
    # noinspection bad-context-manager
    with source.geopackage.connection as conn:
        if not has_metadata(conn, name=source.name):
            return
        references, records = fetch_metadata(
            conn, name=source.name, exclude_row=exclude_row)
    references, records = _remap_rows(
        references, records=records, row_id_map=row_id_map)
    target.geopackage.enable_metadata_extension()
    keepers = []
    for reference in references:
        if hasattr(reference, TABLE_NAME):
            reference.table_name = target.name
            keepers.append(reference)
    if not is_same:
        lut = {}
        for record in records:
            id_, *record = record.as_record()
            new_id = target.geopackage.metadata.add_metadata(*record)
            lut[id_] = new_id
        for reference in keepers:
            reference.file_id = lut[reference.file_id]
            if reference.parent_id:
                reference.parent_id = lut[reference.parent_id]
    target.geopackage.metadata.add_references(keepers)
# End copy_metadata function


def _remap_rows(references: REFERENCE_ITERABLE,
                records: list[MetadataRecord],
                row_id_map: dict[int, int] | None) \
        -> tuple[REFERENCE_ITERABLE, list[MetadataRecord]]:
    """
    Remap Rows when where clause used during copying thus possibly changing
    the row count in the target Table or Feature Class
    """
    if row_id_map is None:
        return references, records
    keepers = []
    for reference in references:
        if isinstance(reference, (RowReference, RowColumnReference)):
            if reference.row_id not in row_id_map:
                continue
            reference.row_id = row_id_map[reference.row_id]
        keepers.append(reference)
    ids = {ref.file_id for ref in keepers}
    ids.update(ref.parent_id for ref in keepers if ref.parent_id)
    records = [record for record in records if record.id in ids]
    return keepers, records
# End _remap_rows function


def fetch_metadata(conn: 'Connection', name: str, exclude_row: bool = False) \
        -> tuple[REFERENCE_ITERABLE, list[MetadataRecord]]:
    """
    Fetch Metadata and Metadata References
    """
    references = []
    cursor = conn.execute(SELECT_METADATA_REFERENCE_BY_TABLE_NAME, (name,))
    for record in cursor.fetchall():
        try:
            references.append(from_record(record))
        except ValueError:  # pragma: no cover
            pass
    if exclude_row:
        references = [r for r in references
                      if not isinstance(r, (RowReference, RowColumnReference))]
    ids = {ref.file_id for ref in references}
    ids.update(ref.parent_id for ref in references if ref.parent_id)
    records = []
    cursor = conn.execute(SELECT_METADATA)
    for record in cursor.fetchall():
        id_, scope, uri, mime_type, metadata = record
        if id_ not in ids:
            continue
        records.append(MetadataRecord(
            id_=id_, uri=uri, scope=scope, metadata=metadata, mime_type=mime_type))
    return references, records
# End fetch_metadata function


def from_record(record: REFERENCE_RECORD) -> REFERENCE:
    """
    From Record to Reference
    """
    (scope, table_name, column_name, row_id, timestamp,
     file_id, parent_id) = record
    if scope == MetadataReferenceScope.geopackage:
        return GeoPackageReference(
            file_id=file_id, parent_id=parent_id, timestamp=timestamp)
    if table_name is None:
        raise ValueError(f'Table Name cannot be None for scope "{scope}"')
    if scope == MetadataReferenceScope.table:
        return TableReference(
            table_name=table_name, file_id=file_id, parent_id=parent_id,
            timestamp=timestamp)
    elif scope == MetadataReferenceScope.column and column_name is not None:
        return ColumnReference(
            table_name=table_name, column_name=column_name, file_id=file_id,
            parent_id=parent_id, timestamp=timestamp)
    elif scope == MetadataReferenceScope.row and row_id is not None:
        return RowReference(
            table_name=table_name, row_id=row_id, file_id=file_id,
            parent_id=parent_id, timestamp=timestamp)
    elif scope == MetadataReferenceScope.row_col and (
            column_name is not None and row_id is not None):
        return RowColumnReference(
            table_name=table_name, column_name=column_name, row_id=row_id,
            file_id=file_id, parent_id=parent_id, timestamp=timestamp)
    else:  # pragma: no cover
        raise ValueError(f'Unknown metadata scope "{scope}" or None value '
                         f'encountered for a required value')
# End from_record function


def has_metadata(conn: 'Connection', name: str) -> bool:
    """
    Has Metadata entries for a Table or Feature Class
    """
    if not has_metadata_extension(conn):
        return False
    cursor = conn.execute(SELECT_TABLE_METADATA_ID, (name,))
    return bool(cursor.fetchall())
# End has_metadata function


def has_metadata_extension(conn: 'Connection') -> bool:
    """
    Has Metadata Extension Tables
    """
    return has_table_checker(conn, HAS_METADATA)
# End has_metadata_extension function


def add_metadata_extension(conn: 'Connection') -> None:
    """
    Add Metadata Extension Tables and Entries
    """
    add_extensions(conn)
    conn.executemany(INSERT_EXTENSION, METADATA_RECORDS)
    conn.execute(CREATE_METADATA)
    conn.execute(CREATE_METADATA_REFERENCE)
# End add_metadata_extension function


if __name__ == '__main__':  # pragma: no cover
    pass
