# -*- coding: utf-8 -*-
"""
Metadata Extension Tests
"""


from pytest import fixture, mark, raises

from crs import WGS_1984_UTM_Zone_23N
from fudgeo.enumeration import FieldType, MetadataScope, ShapeType
from fudgeo.extension.metadata import (
    ColumnReference, GeoPackageReference, Metadata, RowColumnReference,
    RowReference, TableReference)
from fudgeo.geometry import LineString, Point
from fudgeo.geopkg import Field, GeoPackage, SpatialReferenceSystem


@mark.parametrize('on_create, post_create', [
    (True, False),
    (False, False),
    (False, True),
    (True, True),
])
def test_create_geopackage(tmp_path, on_create, post_create):
    """
    Test create geopackage
    """
    path = tmp_path / 'test.gpkg'
    pkg = GeoPackage.create(path, enable_metadata=on_create)
    assert pkg.is_metadata_enabled is on_create
    if not on_create:
        assert pkg.metadata is None
    else:
        assert isinstance(pkg.metadata, Metadata)
    if post_create:
        assert pkg.enable_metadata_extension() is True
        assert pkg.is_metadata_enabled is True
        assert isinstance(pkg.metadata, Metadata)
    pkg.connection.close()
    if path.exists():
        try:
            path.unlink()
        except PermissionError:
            pass
# End test_create_geopackage function


@fixture(scope='function')
def example1(tmp_path, random_utm_coordinates) -> GeoPackage:
    """
    Geopackage for Example 1
    """
    scopes = (MetadataScope.undefined, MetadataScope.undefined,
              MetadataScope.undefined, MetadataScope.series,
              MetadataScope.dataset, MetadataScope.feature_type,
              MetadataScope.feature, MetadataScope.attribute_type,
              MetadataScope.attribute)
    path = tmp_path / 'test.gpkg'
    pkg = GeoPackage.create(path, enable_metadata=True)
    srs = SpatialReferenceSystem(
        name='WGS_1984_UTM_Zone_23N', organization='EPSG',
        org_coord_sys_id=32623, definition=WGS_1984_UTM_Zone_23N)
    fields = Field(name='overhead_clearance', data_type=FieldType.double),
    roads = pkg.create_feature_class(
        name='roads', srs=srs, shape_type=ShapeType.linestring,
        fields=fields)
    bridge = pkg.create_feature_class(
        name='bridge', srs=srs, shape_type=ShapeType.linestring,
        fields=fields)
    eastings, northings = random_utm_coordinates
    records = []
    for begin_east, end_east, begin_north, end_north in zip(
            eastings[:1000], eastings[1000:2000],
            northings[:1000], northings[1000:2000]):
        line = LineString([(begin_east, begin_north), (end_east, end_north)],
                          srs_id=srs.srs_id)
        records.append((line, 12.3))
    with pkg.connection as conn:
        conn.executemany(f"""
            INSERT INTO {roads.name} ({roads.geometry_column_name}, overhead_clearance) 
            VALUES (?, ?)""", records)
        conn.executemany(f"""
            INSERT INTO {bridge.name} ({bridge.geometry_column_name}, overhead_clearance) 
            VALUES (?, ?)""", records)
    metadata = pkg.metadata
    uri = 'https://www.isotc211.org/2005/gmd'
    for scope in scopes:
        metadata.add_metadata(uri=uri, scope=scope)
    return pkg
# End example1 function


@fixture(scope='function')
def example2(tmp_path, random_utm_coordinates) -> GeoPackage:
    """
    Geopackage for Example 2
    """
    scopes = (MetadataScope.field_session, MetadataScope.undefined,
              MetadataScope.undefined, MetadataScope.undefined,
              MetadataScope.undefined, MetadataScope.undefined,
              MetadataScope.undefined, MetadataScope.undefined,
              MetadataScope.undefined, MetadataScope.feature_type,
              MetadataScope.feature, MetadataScope.attribute,
              MetadataScope.attribute, MetadataScope.feature,
              MetadataScope.attribute, MetadataScope.attribute,
              MetadataScope.feature, MetadataScope.attribute,
              MetadataScope.attribute)
    path = tmp_path / 'test.gpkg'
    pkg = GeoPackage.create(path, enable_metadata=True)
    srs = SpatialReferenceSystem(
        name='WGS_1984_UTM_Zone_23N', organization='EPSG',
        org_coord_sys_id=32623, definition=WGS_1984_UTM_Zone_23N)
    fields = [Field(name='category', data_type=FieldType.integer),
              Field(name='point', data_type=FieldType.integer)]
    poi = pkg.create_feature_class(name='poi', srs=srs, fields=fields)
    eastings, northings = random_utm_coordinates
    records = []
    for i, (easting, northing) in enumerate(zip(eastings, northings)):
        records.append((Point(x=easting, y=northing, srs_id=srs.srs_id),
                        i // 100, easting + northing))
    with pkg.connection as conn:
        conn.executemany(f"""
            INSERT INTO {poi.name} ({poi.geometry_column_name}, category, point)
            VALUES (?, ?, ?)""", records)
    metadata = pkg.metadata
    uri = 'https://schemas.opengis.net/iso/19139/'
    for scope in scopes:
        metadata.add_metadata(uri=uri, scope=scope)
    return pkg
# End example2 function


def test_add_metadata_hierarchical_example1(example1):
    """
    Test add metadata using Hierarchical Metadata Example
    """
    pkg = example1
    metadata = pkg.metadata
    connection = metadata._geopackage.connection
    cursor = connection.execute("""SELECT COUNT(1) AS C FROM gpkg_metadata""")
    count, = cursor.fetchone()
    assert count == 9
    cursor = connection.execute("""SELECT id FROM gpkg_metadata""")
    assert [i for i, in cursor.fetchall()] == list(range(1, 10))
    reference = TableReference(table_name='roads', file_id=4, parent_id=1)
    references = [
        TableReference(table_name='roads', file_id=5, parent_id=4),
        TableReference(table_name='roads', file_id=6, parent_id=5),
        ColumnReference(table_name='roads', column_name='overhead_clearance',
                        file_id=8, parent_id=5),
        RowReference(table_name='bridge', row_id=987, file_id=7, parent_id=5),
        RowColumnReference(
            table_name='bridge', column_name='overhead_clearance',
            row_id=987, file_id=7, parent_id=5)
    ]
    metadata.add_references(reference)
    metadata.add_references(references)
    cursor = connection.execute(
        """SELECT COUNT(1) AS C FROM gpkg_metadata_reference""")
    count, = cursor.fetchone()
    assert count == 6
# End test_add_metadata_hierarchical_example1 function


@mark.parametrize('feature_class', [
    False,
    True
])
@mark.parametrize('cross_geopackage', [
    False,
    True
])
def test_copy_filtered_row_metadata(setup_geopackage, mem_gpkg, feature_class, cross_geopackage):
    """
    Keep row and cell metadata attached to the record copied from the source.
    """
    _, gpkg, srs, _ = setup_geopackage
    target = mem_gpkg if cross_geopackage else gpkg
    fields = Field('site', FieldType.text),
    sites = ('Old Highway', 'Willow Creek', 'Cedar Creek', 'Birch Creek')
    if feature_class:
        source = gpkg.create_feature_class('surveys', srs=srs, fields=fields)
        columns = f'{source.geometry_column_name}, site'
        values = '?, ?'
        rows = [(Point(x=i, y=i, srs_id=srs.srs_id), site)
                for i, site in enumerate(sites)]
    else:
        source = gpkg.create_table('surveys', fields=fields)
        columns = 'site'
        values = '?'
        rows = [(site,) for site in sites]
    with gpkg.connection as conn:
        conn.executemany(
            f'INSERT INTO surveys ({columns}) VALUES ({values})', rows)

    gpkg.enable_metadata_extension()
    metadata = gpkg.metadata
    uri = 'https://example.org/survey'
    excluded = metadata.add_metadata(uri, metadata='Old Highway')
    parent = metadata.add_metadata(uri, metadata='Survey methods')
    included = metadata.add_metadata(uri, metadata='Cedar Creek')
    metadata.add_references([
        RowReference('surveys', 1, excluded),
        RowReference('surveys', 3, included, parent_id=parent),
        RowColumnReference('surveys', 'site', 3, included, parent_id=parent),
    ])

    source.copy('recent_surveys', where_clause='ROWID >= 2', geopackage=target)

    with target.connection as cout:
        cursor = cout.execute("""
            SELECT ROWID, site
            FROM recent_surveys
            ORDER BY ROWID
        """)
        assert cursor.fetchall() == [(1, 'Willow Creek'),
                                     (2, 'Cedar Creek'),
                                     (3, 'Birch Creek')]
        cursor = cout.execute("""
            SELECT ref.reference_scope, ref.column_name, recent.site
            FROM gpkg_metadata_reference AS ref 
                JOIN recent_surveys AS recent ON recent.ROWID = ref.row_id_value
                JOIN gpkg_metadata AS document ON document.id = ref.md_file_id
                JOIN gpkg_metadata AS parent ON parent.id = ref.md_parent_id
            WHERE ref.table_name = 'recent_surveys'
            ORDER BY ref.reference_scope""")
        assert cursor.fetchall() == [('row', None, 'Cedar Creek'),
                                     ('row/col', 'site', 'Cedar Creek')]
        cursor = cout.execute("""
            SELECT COUNT(1) AS CNT
            FROM gpkg_metadata_reference
            WHERE table_name = 'recent_surveys'""")
        assert cursor.fetchone() == (2,)
        if cross_geopackage:
            cursor = cout.execute("""
                SELECT COUNT(1) AS CNT
                FROM gpkg_metadata
            """)
            assert cursor.fetchone() == (2,)
# End test_copy_filtered_row_metadata function


@mark.parametrize('feature_class', [
    False,
    True
])
@mark.parametrize('cross_geopackage', [
    False,
    True
])
def test_copy_filtered_row_metadata_random_order(
        setup_geopackage, mem_gpkg, feature_class, cross_geopackage):
    """
    Keep row metadata attached to records selected by a random subquery.
    """
    _, gpkg, srs, _ = setup_geopackage
    target = mem_gpkg if cross_geopackage else gpkg
    fields = Field('site', FieldType.text),
    if feature_class:
        source = gpkg.create_feature_class('surveys', srs=srs, fields=fields)
        columns = f'{source.geometry_column_name}, site'
        values = '?, ?'
        rows = [(Point(x=i, y=i, srs_id=srs.srs_id), f'Site {i}')
                for i in range(1, 7)]
    else:
        source = gpkg.create_table('surveys', fields=fields)
        columns = 'site'
        values = '?'
        rows = [(f'Site {i}',) for i in range(1, 7)]
    with gpkg.connection as conn:
        conn.executemany(
            f'INSERT INTO surveys ({columns}) VALUES ({values})', rows)

    gpkg.enable_metadata_extension()
    references = []
    for row_id in range(1, 7):
        metadata_id = gpkg.metadata.add_metadata(
            'https://example.org/survey', metadata=f'Site {row_id}')
        references.extend([
            RowReference('surveys', row_id, metadata_id),
            RowColumnReference('surveys', 'site', row_id, metadata_id),
        ])
    gpkg.metadata.add_references(references)

    calls = 0

    def random_value():
        nonlocal calls
        call = calls
        calls += 1
        if call < 6:
            return call
        return 11 - call

    gpkg.connection.create_function('random', 0, random_value)
    where_clause = (
        'ROWID IN (SELECT ROWID FROM surveys ORDER BY random() LIMIT 2)')
    source.copy('random_surveys', where_clause=where_clause, geopackage=target)

    with target.connection as conn:
        cursor = conn.execute("""
            SELECT recent.site, document.metadata, reference.reference_scope
            FROM gpkg_metadata_reference AS reference
                JOIN random_surveys AS recent
                    ON recent.ROWID = reference.row_id_value
                JOIN gpkg_metadata AS document
                    ON document.id = reference.md_file_id
            WHERE reference.table_name = 'random_surveys'
        """)
        actual = set(cursor.fetchall())
    assert actual == {
        (site, site, scope)
        for site in ('Site 1', 'Site 2')
        for scope in ('row', 'row/col')
    }
# End test_copy_filtered_row_metadata_random_order function


@mark.parametrize('feature_class', [
    False,
    True
])
@mark.parametrize('cross_geopackage', [
    False,
    True
])
def test_copy_filtered_row_metadata_no_matches(
        setup_geopackage, mem_gpkg, feature_class, cross_geopackage):
    """
    Do not copy row metadata when a filter excludes all rows.
    """
    _, gpkg, srs, _ = setup_geopackage
    target = mem_gpkg if cross_geopackage else gpkg
    fields = Field('site', FieldType.text),
    if feature_class:
        source = gpkg.create_feature_class('surveys', srs=srs, fields=fields)
        columns = f'{source.geometry_column_name}, site'
        values = '?, ?'
        rows = [(Point(x=i, y=i, srs_id=srs.srs_id), f'Site {i}')
                for i in range(3)]
    else:
        source = gpkg.create_table('surveys', fields=fields)
        columns = 'site'
        values = '?'
        rows = [(f'Site {i}',) for i in range(3)]
    with gpkg.connection as conn:
        conn.executemany(
            f'INSERT INTO surveys ({columns}) VALUES ({values})', rows)

    gpkg.enable_metadata_extension()
    metadata_id = gpkg.metadata.add_metadata(
        'https://example.org/survey', metadata='Site 1')
    gpkg.metadata.add_references([
        RowReference('surveys', 2, metadata_id),
        RowColumnReference('surveys', 'site', 2, metadata_id),
    ])

    source.copy('empty_surveys', where_clause='ROWID > 3', geopackage=target)

    with target.connection as conn:
        cursor = conn.execute('SELECT COUNT(1) FROM empty_surveys')
        assert cursor.fetchone() == (0,)
        cursor = conn.execute("""
                               SELECT COUNT(1)
                               FROM gpkg_metadata_reference
                               WHERE table_name = 'empty_surveys'
                               """)
        assert cursor.fetchone() == (0,)
        if cross_geopackage:
            assert conn.execute(
                'SELECT COUNT(1) FROM gpkg_metadata').fetchone() == (0,)
# End test_copy_filtered_row_metadata_no_matches function


def test_add_metadata_hierarchical_example1_and_copy(example1, mem_gpkg):
    """
    Test add metadata using Hierarchical Metadata Example and copying
    """
    pkg = example1
    metadata = pkg.metadata
    connection = metadata._geopackage.connection
    cursor = connection.execute("""SELECT COUNT(1) AS C FROM gpkg_metadata""")
    count, = cursor.fetchone()
    assert count == 9
    cursor = connection.execute("""SELECT id FROM gpkg_metadata""")
    assert [i for i, in cursor.fetchall()] == list(range(1, 10))
    reference = TableReference(table_name='roads', file_id=4, parent_id=1)
    references = [
        TableReference(table_name='roads', file_id=5, parent_id=4),
        TableReference(table_name='roads', file_id=6, parent_id=5),
        ColumnReference(table_name='roads', column_name='overhead_clearance',
                        file_id=8, parent_id=5),
        RowReference(table_name='bridge', row_id=987, file_id=7, parent_id=5),
        RowColumnReference(
            table_name='bridge', column_name='overhead_clearance',
            row_id=987, file_id=7, parent_id=5)
    ]
    metadata.add_references(reference)
    metadata.add_references(references)
    sql_ref = """SELECT COUNT(1) AS C FROM gpkg_metadata_reference"""
    sql = """SELECT COUNT(1) AS C FROM gpkg_metadata"""
    cursor = connection.execute(sql_ref)
    count, = cursor.fetchone()
    assert count == 6
    cursor = connection.execute(sql)
    count, = cursor.fetchone()
    assert count == 9

    fc = pkg['roads']
    assert fc is not None
    fc.copy('roads_copy')

    cursor = connection.execute(sql_ref)
    count, = cursor.fetchone()
    assert count == 10
    cursor = connection.execute(sql)
    count, = cursor.fetchone()
    assert count == 9

    assert mem_gpkg.is_metadata_enabled is False
    fc.copy('roads_copy', geopackage=mem_gpkg)
    assert mem_gpkg.is_metadata_enabled is True
    cursor = mem_gpkg.connection.execute(sql_ref)
    count, = cursor.fetchone()
    assert count == 4
    cursor = mem_gpkg.connection.execute(sql)
    count, = cursor.fetchone()
    assert count == 5
# End test_add_metadata_hierarchical_example1_and_copy function


def test_add_metadata_hierarchical_example2(example2):
    """
    Test add metadata using Hierarchical Metadata Example
    """
    pkg = example2
    metadata = pkg.metadata
    connection = metadata._geopackage.connection
    cursor = connection.execute("""SELECT COUNT(1) AS C FROM gpkg_metadata""")
    count, = cursor.fetchone()
    assert count == 19
    cursor = connection.execute("""SELECT id FROM gpkg_metadata""")
    assert [i for i, in cursor.fetchall()] == list(range(1, 20))
    table_name = 'poi'
    references = [
        GeoPackageReference(file_id=1),
        TableReference(table_name=table_name, file_id=1),
        TableReference(table_name=table_name, file_id=10, parent_id=1),
        RowReference(table_name=table_name, row_id=1, file_id=11, parent_id=1),
        RowReference(table_name=table_name, row_id=2, file_id=14, parent_id=1),
        RowReference(table_name=table_name, row_id=3, file_id=17, parent_id=1),
        RowColumnReference(table_name=table_name, column_name='point', row_id=1, file_id=12, parent_id=1),
        RowColumnReference(table_name=table_name, column_name='point', row_id=1, file_id=15, parent_id=1),
        RowColumnReference(table_name=table_name, column_name='point', row_id=1, file_id=18, parent_id=1),
        RowColumnReference(table_name=table_name, column_name='category', row_id=1, file_id=13, parent_id=1),
        RowColumnReference(table_name=table_name, column_name='category', row_id=1, file_id=16, parent_id=1),
        RowColumnReference(table_name=table_name, column_name='category', row_id=1, file_id=19, parent_id=1)
    ]
    metadata.add_references(references)
    sql = """SELECT COUNT(1) AS C FROM gpkg_metadata_reference"""
    cursor = connection.execute(sql)
    count, = cursor.fetchone()
    assert count == 12
    table = pkg.feature_classes[table_name]
    table.drop()
    cursor = connection.execute(sql)
    count, = cursor.fetchone()
    assert count == 1
# End test_add_metadata_hierarchical_example2 function


def test_add_metadata_hierarchical_example2_with_copy(example2, mem_gpkg):
    """
    Test add metadata using Hierarchical Metadata Example and copying
    """
    pkg = example2
    metadata = pkg.metadata
    connection = metadata._geopackage.connection
    cursor = connection.execute("""SELECT COUNT(1) AS C FROM gpkg_metadata""")
    count, = cursor.fetchone()
    assert count == 19
    cursor = connection.execute("""SELECT id FROM gpkg_metadata""")
    assert [i for i, in cursor.fetchall()] == list(range(1, 20))
    table_name = 'poi'
    references = [
        GeoPackageReference(file_id=1),
        TableReference(table_name=table_name, file_id=1),
        TableReference(table_name=table_name, file_id=10, parent_id=1),
        RowReference(table_name=table_name, row_id=1, file_id=11, parent_id=1),
        RowReference(table_name=table_name, row_id=2, file_id=14, parent_id=1),
        RowReference(table_name=table_name, row_id=3, file_id=17, parent_id=1),
        RowColumnReference(table_name=table_name, column_name='point', row_id=1, file_id=12, parent_id=1),
        RowColumnReference(table_name=table_name, column_name='point', row_id=1, file_id=15, parent_id=1),
        RowColumnReference(table_name=table_name, column_name='point', row_id=1, file_id=18, parent_id=1),
        RowColumnReference(table_name=table_name, column_name='category', row_id=1, file_id=13, parent_id=1),
        RowColumnReference(table_name=table_name, column_name='category', row_id=1, file_id=16, parent_id=1),
        RowColumnReference(table_name=table_name, column_name='category', row_id=1, file_id=19, parent_id=1)
    ]
    metadata.add_references(references)
    sql_ref = """SELECT COUNT(1) AS C FROM gpkg_metadata_reference"""
    sql = """SELECT COUNT(1) AS C FROM gpkg_metadata"""
    cursor = connection.execute(sql_ref)
    count, = cursor.fetchone()
    assert count == 12
    cursor = connection.execute(sql)
    count, = cursor.fetchone()
    assert count == 19

    table = pkg.feature_classes[table_name]

    table.copy('poi_copy')
    cursor = connection.execute(sql_ref)
    count, = cursor.fetchone()
    assert count == 23
    cursor = connection.execute(sql)
    count, = cursor.fetchone()
    assert count == 19

    assert mem_gpkg.is_metadata_enabled is False
    table.copy('poi_copy', geopackage=mem_gpkg)
    assert mem_gpkg.is_metadata_enabled is True
    cursor = mem_gpkg.connection.execute(sql_ref)
    count, = cursor.fetchone()
    assert count == 11
    cursor = mem_gpkg.connection.execute(sql)
    count, = cursor.fetchone()
    assert count == 11
# End test_add_metadata_hierarchical_example2_with_copy function


def test_copy_metadata_content_to_another_geopackage(setup_geopackage, mem_gpkg):
    """
    Preserve metadata fields when copying a table to another GeoPackage.
    """
    _, gpkg, _, _ = setup_geopackage
    table = gpkg.create_table('surveys', fields=[Field('site', FieldType.text)])
    gpkg.enable_metadata_extension()
    uri = 'https://example.org/survey'
    content = '{"method":"field survey"}'
    file_id = gpkg.metadata.add_metadata(
        uri=uri, scope=MetadataScope.dataset, metadata=content,
        mime_type='application/json')
    gpkg.metadata.add_references(
        TableReference(table_name=table.name, file_id=file_id))

    table.copy('surveys_copy', geopackage=mem_gpkg)

    assert mem_gpkg.connection.execute("""
        SELECT md_standard_uri, md_scope, mime_type, metadata
        FROM gpkg_metadata
        JOIN gpkg_metadata_reference ON md_file_id = id
        WHERE table_name = 'surveys_copy'
    """).fetchall() == [(uri, MetadataScope.dataset, 'application/json', content)]
# End test_copy_metadata_content_to_another_geopackage function


@mark.parametrize('reference', [
    TableReference(table_name='road', file_id=5, parent_id=4),
    ColumnReference(table_name='road', column_name='asdf', file_id=5, parent_id=4),
    RowReference(table_name='road', row_id=10_000, file_id=5, parent_id=4),
    RowColumnReference(table_name='road', row_id=10_000, column_name='asdf', file_id=5, parent_id=4),
])
def test_table_name_validation(example1, reference):
    """
    Test Table Name Validation in Reference Objects
    """
    with raises(ValueError) as context:
        example1.metadata.add_references(reference)
    assert context.value.args[0].startswith('table name "road" not found in GeoPackage(path=')
# End test_table_name_validation function


@mark.parametrize('reference', [
    ColumnReference(table_name='roads', column_name='asdf', file_id=5, parent_id=4),
    RowColumnReference(table_name='roads', row_id=10_000, column_name='asdf', file_id=5, parent_id=4),
])
def test_column_name_validation(example1, reference):
    """
    Test Column Name Validation in Reference Objects
    """
    with raises(ValueError) as context:
        example1.metadata.add_references(reference)
    assert context.value.args[0].startswith('column name "asdf" not found in table "roads"')
# End test_column_name_validation function


@mark.parametrize('reference', [
    RowReference(table_name='roads', row_id=10_000, file_id=5, parent_id=4),
    RowColumnReference(table_name='roads', row_id=10_000, column_name='overhead_clearance', file_id=5, parent_id=4),
])
def test_row_id_validation(example1, reference):
    """
    Test Row ID Validation in Reference Objects
    """
    with raises(ValueError) as context:
        example1.metadata.add_references(reference)
    assert context.value.args[0].startswith('row id 10000 does not exist in table "roads"')
# End test_row_id_validation function


if __name__ == '__main__':  # pragma: no cover
    pass
