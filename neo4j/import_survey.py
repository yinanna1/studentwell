#!/usr/bin/env python3
"""Import original Helsinki spring-2022 records plus codebook-linked answers.

Uses studentwell.py's authenticated Neo4j HTTP client. Python stdlib only.
Response IDs identify rows in one survey, never people across waves.
"""
import argparse
from collections import Counter
import csv
import hashlib
import io
import json
from pathlib import Path
import sys

from studentwell import query

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT.parent / 'data' / 'external' / 'helsinki'
CSV = SOURCE / '2022_5_spring.csv'
WAVE = 'helsinki-2022-spring'
DATASET = 'zenodo-19492338'

IMPORT_BATCH = '''
MATCH (w:SWSurveyWave {id:$wave})
UNWIND $rows AS row
MERGE (r:SWSurveyResponse {id:row.id})
SET r += row.raw_fields, r.source_row=row.source_row, r.name=row.name,
    r.raw_record_sha256=row.raw_record_sha256
MERGE (w)-[:HAS_RESPONSE]->(r)
WITH r,row
UNWIND row.answers AS answer
MATCH (i:SWSurveyItem {id:answer.item_id})
MERGE (r)-[a:ANSWERED]->(i)
SET a.raw_value=answer.raw_value,a.value=answer.value,a.is_missing=answer.is_missing
RETURN count(*) AS answers_upserted
'''

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def read_source():
    metadata = json.loads((SOURCE/'metadata.json').read_text())
    if metadata['metadata']['license']['id'] != 'cc-by-4.0':
        raise ValueError('Unexpected dataset license: review before importing')
    book = json.loads((SOURCE/'graph-codebook.json').read_text())
    if book['codebook_sha256'] != digest(SOURCE/'scale-documentation.xlsx'):
        raise ValueError('Codebook changed: regenerate item mapping after review')
    inventory = json.loads((SOURCE/'inventory.json').read_text())
    expected = next(x for x in inventory if x['file'] == CSV.name)
    if expected['sha256'] != digest(CSV):
        raise ValueError('Original CSV checksum changed: review source before import')
    text = CSV.read_text(encoding='utf-8-sig')
    dialect = csv.Sniffer().sniff(text[:10000], delimiters=',;\t')
    reader = csv.DictReader(io.StringIO(text), dialect=dialect)
    fields = reader.fieldnames
    raw = list(reader)
    if len(raw) != expected['response_rows'] or len(fields) != expected['columns']:
        raise ValueError('CSV shape differs from inspected inventory')
    if len(fields) != len(set(fields)) or len(book['items']) != 44:
        raise ValueError('Duplicate CSV headers or unexpected mapped-item count')
    prepared = []
    for index, record in enumerate(raw, 1):
        if None in record or any(v is None for v in record.values()):
            raise ValueError(f'Malformed CSV row {index}')
        answers = []
        for item in book['items']:
            value = record[item['field']]
            missing = not value.strip()
            number = None
            if not missing:
                try:
                    number = int(value.strip())
                except ValueError:
                    raise ValueError(f'Non-integer item value in row {index}, {item["field"]}')
                if not item['min_value'] <= number <= item['max_value']:
                    raise ValueError(f'Out-of-range value in row {index}, {item["field"]}')
            answers.append({'item_id':WAVE+':'+item['field'], 'raw_value':value,
                            'value':number, 'is_missing':missing})
        canonical = json.dumps(record, sort_keys=True, ensure_ascii=False).encode()
        prepared.append({'id':f'{WAVE}:row-{index:04d}', 'name':f'Survey response {index}',
                         'source_row':index, 'raw_fields':record, 'answers':answers,
                         'raw_record_sha256':hashlib.sha256(canonical).hexdigest()})
    return raw, prepared, fields, book

def load(prepared, fields, book):
    previous = query('MATCH (w:SWSurveyWave {id:$id}) RETURN w.source_sha256 AS hash', {'id':WAVE})
    if previous and previous[0]['hash'] != digest(CSV):
        raise ValueError('An existing wave has a different source hash. Migration required.')
    for label in ['SWSurveyDataset','SWSurveyWave','SWSurveyResponse','SWSurveyItem',
                  'SWSurveyConstruct','SWSurveyServiceCategory']:
        query(f'CREATE CONSTRAINT {label.lower()}_id IF NOT EXISTS FOR (n:{label}) REQUIRE n.id IS UNIQUE')
    query('''MERGE (d:SWSurveyDataset {id:$dataset})
      SET d.name='University Student Well-being During Covid-19',
          d.doi='10.5281/zenodo.19492338',d.url='https://zenodo.org/records/19492338',
          d.institution='University of Helsinki',d.license='CC BY 4.0',
          d.design='Repeated cross-sectional; responses cannot be linked across waves',
          d.authors=$authors
      MERGE (w:SWSurveyWave {id:$wave})
      SET w.name='Spring 2022 survey',w.source_file=$file,w.source_sha256=$sha,
          w.original_columns=$fields,w.response_count=$count,w.import_status='loading',
          w.codebook_sha256=$booksha,
          w.filtering='All source rows imported. No response-quality filtering or scale scoring.',
          w.missing_policy='Blank item responses remain unknown, never automatically zero.'
      MERGE (d)-[:HAS_WAVE]->(w)''',
      {'dataset':DATASET,'wave':WAVE,'file':CSV.name,'sha':digest(CSV),
       'fields':fields,'count':len(prepared),'booksha':book['codebook_sha256'],
       'authors':['Inka Niikkonen','Lauri Hietajärvi','Katja Upadyaya','Katariina Salmela-Aro']})
    query('''UNWIND $rows AS row
      MERGE (c:SWSurveyServiceCategory {id:row.id}) SET c.name=row.name''',
      {'rows':[{'id':WAVE+':'+c['id'],'name':c['name']} for c in book['categories']]})
    items=[]
    for item in book['items']:
        entry={**item,'id':WAVE+':'+item['field'],
               'construct_id':WAVE+':'+item['construct_id']}
        entry['category_id']=WAVE+':'+item['service_category_id'] if item['service_category_id'] else None
        items.append(entry)
    query('''MATCH (w:SWSurveyWave {id:$wave})
      UNWIND $items AS row
      MERGE (i:SWSurveyItem {id:row.id})
      SET i.name=row.name,i.field=row.field,i.kind=row.kind,
          i.min_value=row.min_value,i.max_value=row.max_value,
          i.codebook_sheet=row.codebook_sheet,i.codebook_row=row.codebook_row
      MERGE (c:SWSurveyConstruct {id:row.construct_id}) SET c.name=row.construct_name
      MERGE (w)-[:INCLUDES_ITEM]->(i)
      MERGE (i)-[:MEASURES]->(c)
      WITH i,row
      OPTIONAL MATCH (cat:SWSurveyServiceCategory {id:row.category_id})
      FOREACH (_ IN CASE WHEN cat IS NULL THEN [] ELSE [1] END |
        MERGE (i)-[:ABOUT_CATEGORY]->(cat))''', {'wave':WAVE,'items':items})
    for start in range(0,len(prepared),100):
        query(IMPORT_BATCH, {'wave':WAVE,'rows':prepared[start:start+100]})
        print(f'Imported {min(start+100,len(prepared))}/{len(prepared)} survey responses', flush=True)
    query('MATCH (w:SWSurveyWave {id:$wave}) SET w.import_status="complete"', {'wave':WAVE})

def snapshot():
    return query('''MATCH (w:SWSurveyWave {id:$wave})-[:HAS_RESPONSE]->(r)
      OPTIONAL MATCH (r)-[a:ANSWERED]->(:SWSurveyItem)
      RETURN count(DISTINCT r) AS responses,count(a) AS answers''', {'wave':WAVE})[0]

def verify(raw,prepared,fields,book):
    checks=[]
    expected_count={'responses':len(prepared),'answers':len(prepared)*len(book['items'])}
    checks.append({'test':'response and answer counts','passed':snapshot()==expected_count,
                   'expected':expected_count,'actual':snapshot()})
    actual=query('''MATCH (:SWSurveyWave {id:$wave})-[:HAS_RESPONSE]->(r)
      RETURN r.source_row AS row,properties(r) AS properties ORDER BY row''',{'wave':WAVE})
    matches=len(actual)==len(raw) and all(
        all(a['properties'].get(field)==record[field] for field in fields)
        for a,record in zip(actual,raw))
    checks.append({'test':'all original 158 columns preserved for every response','passed':matches})
    actual_hist=query('''MATCH (:SWSurveyWave {id:$wave})-[:HAS_RESPONSE]->(r)-[a:ANSWERED]->(i)
      RETURN i.field AS field,a.raw_value AS raw,a.is_missing AS missing,
             a.value AS value,count(*) AS count''',{'wave':WAVE})
    expected=Counter((i['field'],r[i['field']],not r[i['field']].strip(),
                      None if not r[i['field']].strip() else int(r[i['field']]))
                     for r in raw for i in book['items'])
    observed=Counter({(a['field'],a['raw'],a['missing'],a['value']):a['count'] for a in actual_hist})
    checks.append({'test':'all 44 raw and typed answer distributions equal source','passed':expected==observed})
    checks.append({'test':'missing answers never become zero','passed':not query('''
      MATCH (:SWSurveyWave {id:$wave})-[:HAS_RESPONSE]->()-[a:ANSWERED]->()
      WHERE a.is_missing AND a.value IS NOT NULL RETURN a.value LIMIT 1''',{'wave':WAVE})})
    schema=query('''MATCH (:SWSurveyWave {id:$wave})-[:INCLUDES_ITEM]->(i)-[:MEASURES]->(c)
      RETURN count(DISTINCT i) AS items,count(DISTINCT c) AS constructs''',{'wave':WAVE})[0]
    checks.append({'test':'44 mapped questions and 5 constructs','passed':schema=={'items':44,'constructs':5}})
    service_integrity=query('''MATCH (i:SWSurveyItem)-[:ABOUT_CATEGORY]->(c)
      WHERE i.id STARTS WITH $wave
      RETURN count(*) AS links,count(DISTINCT c) AS categories,
             collect(DISTINCT i.kind) AS kinds''',{'wave':WAVE})[0]
    checks.append({'test':'only service-use and helpfulness items map to 5 categories',
        'passed':service_integrity['links']==10 and service_integrity['categories']==5
                 and set(service_integrity['kinds'])=={'service_use','perceived_helpfulness'}})
    raw_using=sum(r['palvelu_3'].strip()=='1' for r in raw)
    used=query('''MATCH (:SWSurveyWave {id:$wave})-[:HAS_RESPONSE]->(r)-[a:ANSWERED]->(i:SWSurveyItem)
      WHERE i.field='palvelu_3' AND a.value=1 RETURN count(r) AS count''',{'wave':WAVE})[0]['count']
    checks.append({'test':'academic-advising reported-use count matches CSV','passed':used==raw_using})
    query(IMPORT_BATCH,{'wave':WAVE,'rows':prepared[:3]})
    checks.append({'test':'reimporting records creates no duplicate responses or answers',
                   'passed':snapshot()==expected_count})
    report={'dataset':DATASET,'wave':WAVE,'source_sha256':digest(CSV),
            'checks':checks,'passed':sum(c['passed'] for c in checks),'total':len(checks),
            'survey_counts':snapshot(),
            'note':'Import fidelity checks only. No causal, clinical, or representativeness claim.'}
    (ROOT/'results'/'survey-verification.json').write_text(json.dumps(report,indent=2)+'\n')
    if not all(c['passed'] for c in checks):
        raise RuntimeError('Survey verification failed: '+json.dumps(report))
    return report

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command',choices=['validate','load','check'])
    args=parser.parse_args()
    raw,prepared,fields,book=read_source()
    if args.command=='validate':
        print(f'Validated {len(raw)} rows, {len(fields)} original columns, {len(book["items"])} mapped items.')
        return
    if args.command=='load':
        load(prepared,fields,book)
    print(json.dumps(verify(raw,prepared,fields,book),indent=2))

if __name__=='__main__':
    try:
        main()
    except (ValueError,RuntimeError) as exc:
        print('Error: '+str(exc),file=sys.stderr)
        sys.exit(1)
