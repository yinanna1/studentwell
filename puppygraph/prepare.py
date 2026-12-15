"""Prepare PuppyGraph's PostgreSQL seed and graph schema from StudentWell's directory."""
import json
import os
from pathlib import Path

HERE = Path(__file__).resolve().parent
directory = json.loads((HERE.parent / 'neo4j/data/services.json').read_text())

def sql_value(value):
    if value is None:
        return 'NULL'
    return "'" + value.replace("'", "''") + "'"

def columns(names):
    return [{'name': name, 'type': 'STRING'} for name in names]

def source(table, names):
    return {'externalDataSource': {
        'enabled': True,
        'catalog': 'studentwell',
        'schema': 'public',
        'table': table,
        'mappedField': [{'sourceFieldName': n, 'targetFieldName': n} for n in names],
    }}

sql = ['BEGIN;']
schema = {'catalog': [{
    'name': 'studentwell',
    'type': 'postgresql',
    'jdbc': {
        'username': 'postgres',
        'password': os.environ['STUDENTWELL_POSTGRES_PASSWORD'],
        'jdbcUri': 'jdbc:postgresql://postgres:5432/studentwell',
    },
}], 'node': [], 'edge': []}

def table_rows(table, names, rows):
    fields = ['id text PRIMARY KEY', *(name + ' text' for name in names[1:])]
    sql.append(f"CREATE TABLE {table} ({', '.join(fields)});")
    for row in rows:
        values = ', '.join(sql_value(row.get(name)) for name in names)
        sql.append(f"INSERT INTO {table} ({', '.join(names)}) VALUES ({values});")

for table, key, label, properties in [
    ('concern', 'concerns', 'SWConcern', ['name', 'category']),
    ('service', 'services', 'SWService', ['name', 'provider', 'eligibility', 'eligibility_status', 'eligibility_source_id']),
    ('mapping', 'mappings', 'SWMapping', ['basis', 'rationale', 'review_status']),
    ('source_document', 'sources', 'SWSource', ['title', 'url']),
]:
    names = ['id', *properties]
    rows = directory[key]
    if key == 'mappings':
        rows = [dict(row, review_status='prototype_reviewed') for row in rows]
    table_rows(table, names, rows)
    schema['node'].append({
        'label': label, 'dataSourceGroup': source(table, names),
        'id': columns(['id']), 'attribute': columns(properties),
    })

for table, label, origin, target, key, target_key in [
    ('maps_concern', 'MAPS_CONCERN', 'SWMapping', 'SWConcern', 'mappings', 'concern_id'),
    ('maps_service', 'MAPS_SERVICE', 'SWMapping', 'SWService', 'mappings', 'service_id'),
    ('supported_by', 'SUPPORTED_BY', 'SWMapping', 'SWSource', 'mappings', 'source_id'),
    ('documented_by', 'DOCUMENTED_BY', 'SWService', 'SWSource', 'services', 'source_id'),
]:
    names = ['id', 'from_id', 'to_id']
    rows = [{'id': r['id'], 'from_id': r['id'], 'to_id': r[target_key]} for r in directory[key]]
    table_rows(table, names, rows)
    schema['edge'].append({
        'label': label, 'fromNodeLabel': origin, 'toNodeLabel': target,
        'dataSourceGroup': source(table, names), 'id': columns(['id']),
        'fromKey': columns(['from_id']), 'toKey': columns(['to_id']),
    })

sql.append('COMMIT;')
(HERE / 'seed.sql').write_text('\n'.join(sql) + '\n')
(HERE / 'schema.json').write_text(json.dumps(schema, indent=2) + '\n')
print('Prepared four node tables and four edge tables from the service directory.')
