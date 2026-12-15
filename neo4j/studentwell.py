#!/usr/bin/env python3
"""StudentWell Neo4j prototype. Python standard library only."""
import argparse
import base64
import json
import os
from pathlib import Path
import secrets
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent
DATA = ROOT / 'data' / 'services.json'

RETRIEVE = '''
MATCH (c:SWConcern)<-[:MAPS_CONCERN]-(m:SWMapping)-[:MAPS_SERVICE]->(s:SWService)
MATCH (m)-[:SUPPORTED_BY]->(src:SWSource)
MATCH (d:SWDepartment)-[:PROVIDES]->(s)
WHERE c.id IN $concerns AND m.review_status = 'prototype_reviewed'
RETURN s.id AS service_id, s.name AS service, c.id AS concern,
       d.name AS provider, coalesce(s.eligibility, 'Unknown: verify with provider') AS eligibility,
       s.eligibility_status AS eligibility_status,
       m.basis AS mapping_basis, m.rationale AS explanation, src.url AS source
ORDER BY service_id, concern
'''
IMPORT = '''
UNWIND $sources AS row
MERGE (n:SWSource {id:row.id}) SET n += row, n.reviewed_at=$date
WITH count(*) AS sourceCount
UNWIND $concerns AS row
MERGE (n:SWConcern {id:row.id}) SET n += row
WITH count(*) AS concernCount
UNWIND $services AS row
MERGE (s:SWService {id:row.id})
SET s.name=row.name, s.description=row.description, s.eligibility=row.eligibility,
    s.eligibility_status=row.eligibility_status, s.eligibility_source_id=row.eligibility_source_id
MERGE (d:SWDepartment {id:row.provider_id}) SET d.name=row.provider
MERGE (d)-[:PROVIDES]->(s)
WITH s,row
MATCH (src:SWSource {id:row.source_id}) MERGE (s)-[:DOCUMENTED_BY]->(src)
WITH count(*) AS serviceCount
UNWIND $mappings AS row
MATCH (s:SWService {id:row.service_id}), (c:SWConcern {id:row.concern_id}),
      (src:SWSource {id:row.source_id})
MERGE (m:SWMapping {id:row.id})
SET m.basis=row.basis, m.rationale=row.rationale, m.review_status='prototype_reviewed',
    m.reviewed_at=$date
MERGE (m)-[:MAPS_SERVICE]->(s)
MERGE (m)-[:MAPS_CONCERN]->(c)
MERGE (m)-[:SUPPORTED_BY]->(src)
RETURN count(*) AS mappings_loaded
'''

def config():
    env = {}
    path = ROOT / '.env'
    if path.exists():
        for line in path.read_text().splitlines():
            if '=' in line and not line.startswith('#'):
                key, value = line.split('=', 1)
                env[key] = value
    return {**env, **os.environ}

def query(statement, parameters=None):
    cfg = config()
    password = cfg.get('NEO4J_PASSWORD')
    if not password:
        raise RuntimeError('Run python3 studentwell.py init first, or set NEO4J_PASSWORD.')
    host = cfg.get('NEO4J_HTTP_URL', 'http://127.0.0.1:17474').rstrip('/')
    database = cfg.get('NEO4J_DATABASE', 'neo4j')
    auth = base64.b64encode(('neo4j:' + password).encode()).decode()
    req = Request(host + '/db/' + database + '/query/v2',
                  data=json.dumps({'statement':statement, 'parameters':parameters or {}}).encode(),
                  headers={'Content-Type':'application/json','Accept':'application/json',
                           'Authorization':'Basic ' + auth})
    try:
        with urlopen(req, timeout=30) as response:
            result = json.load(response)
    except HTTPError as exc:
        raise RuntimeError(f'Neo4j HTTP {exc.code}: {exc.read().decode()}') from exc
    if result.get('errors'):
        raise RuntimeError(json.dumps(result['errors']))
    data = result.get('data', {})
    return [dict(zip(data.get('fields', []), row)) for row in data.get('values', [])]

def validate(data):
    groups = ('sources','concerns','services','mappings')
    ids = {}
    for group in groups:
        rows = data[group]
        ids[group] = {r['id'] for r in rows}
        if len(ids[group]) != len(rows):
            raise ValueError(f'Duplicate IDs in {group}')
    for source in data['sources']:
        if not source['url'].startswith('https://'):
            raise ValueError('Every source needs an HTTPS URL')
    for service in data['services']:
        if service['source_id'] not in ids['sources']:
            raise ValueError('Service source does not exist')
        if (service['eligibility'] is None) != (service['eligibility_status'] == 'unknown'):
            raise ValueError('Eligibility status and value disagree')
        if service['eligibility_source_id'] is not None and service['eligibility_source_id'] not in ids['sources']:
            raise ValueError('Eligibility source does not exist')
    for m in data['mappings']:
        for field, group in [('service_id','services'),('concern_id','concerns'),('source_id','sources')]:
            if m[field] not in ids[group]:
                raise ValueError(f'Mapping {m["id"]} has missing {field}')
        if not m['rationale'] or m['basis'] not in {'project_interpretation','service_purpose_alignment'}:
            raise ValueError('Mapping needs its interpretation basis and rationale')

def load():
    data = json.loads(DATA.read_text())
    validate(data)
    for label in ['SWSource','SWConcern','SWService','SWDepartment','SWMapping']:
        query(f'CREATE CONSTRAINT {label.lower()}_id IF NOT EXISTS FOR (n:{label}) REQUIRE n.id IS UNIQUE')
    return query(IMPORT, {**data, 'date':data['reviewed_at']})

def counts():
    return query('MATCH (n) WHERE any(l IN labels(n) WHERE l STARTS WITH "SW") RETURN labels(n)[0] AS label,count(*) AS count ORDER BY label')

def check():
    tests = []
    expected = {
        'academic-difficulty':{'writing-center','peer-tutoring'},
        'writing-difficulty':{'writing-center'},
        'social-isolation':{'student-organizations','spiritual-community-groups'},
        'unsupported-concern':set()
    }
    for concern, wanted in expected.items():
        actual = {r['service_id'] for r in query(RETRIEVE, {'concerns':[concern]})}
        tests.append({'test':concern,'passed':actual == wanted,'expected':sorted(wanted),'actual':sorted(actual)})
    rows = query(RETRIEVE, {'concerns':['academic-difficulty','social-isolation']})
    tests.append({'test':'every result has source and rationale','passed':all(r['source'].startswith('https://') and r['explanation'] for r in rows) and len(rows)==4})
    unknown = next(r for r in rows if r['service_id']=='student-organizations')
    tests.append({'test':'unknown eligibility stays unknown','passed':unknown['eligibility_status']=='unknown' and unknown['eligibility'].startswith('Unknown')})
    by_service = {}
    for row in rows:
        by_service.setdefault(row['service_id'],set()).add(row['concern'])
    tests.append({'test':'no invented service covering both concerns','passed':not any(len(v)==2 for v in by_service.values())})
    before = counts()
    rels_before = query('MATCH (:SWMapping)-[r]->() RETURN count(r) AS count')
    load()
    tests.append({'test':'repeat loading preserves node and mapping-edge counts','passed':counts()==before and query('MATCH (:SWMapping)-[r]->() RETURN count(r) AS count')==rels_before})
    invalid = json.loads(DATA.read_text())
    invalid['mappings'][0]['source_id']='missing-source'
    rejected = False
    try:
        validate(invalid)
    except ValueError:
        rejected = True
    tests.append({'test':'reject mapping with nonexistent source','passed':rejected})
    report={'tests':tests,'passed':sum(t['passed'] for t in tests),'total':len(tests),
            'scope':'Curated fixture correctness only, not clinical outcomes or generalization.', 'node_counts':counts()}
    (ROOT/'results'/'verification.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2))
    if not all(t['passed'] for t in tests):
        raise RuntimeError('Verification failed')

def export_browser():
    data = json.loads(DATA.read_text())
    validate(data)
    # JSON primitives match Cypher for these records; map keys need no quotation marks.
    def literal(value):
        if isinstance(value,dict):
            return '{'+', '.join(k+': '+literal(v) for k,v in value.items())+'}'
        if isinstance(value,list):
            return '['+', '.join(literal(v) for v in value)+']'
        return json.dumps(value,ensure_ascii=False)
    statement = IMPORT
    for key in ['sources','concerns','services','mappings']:
        statement=statement.replace('$'+key,literal(data[key]))
    statement=statement.replace('$date',literal(data['reviewed_at']))
    (ROOT/'cypher'/'01-load-browser.cypher').write_text('// Paste this entire query into Neo4j Browser and run. No external CSV or plugin needed.\n'+statement+';\n')
    print('Generated cypher/01-load-browser.cypher')

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('command',choices=['init','wait','validate','load','demo','check','export-browser'])
    p.add_argument('--concerns',nargs='+',default=['academic-difficulty','social-isolation'])
    args=p.parse_args()
    if args.command=='init':
        path=ROOT/'.env'
        if not path.exists():
            fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
            with os.fdopen(fd,'w') as f:
                f.write('NEO4J_PASSWORD='+secrets.token_urlsafe(24)+'\n')
        print('Local password stored in neo4j/.env (excluded from Git).')
    elif args.command=='wait':
        for _ in range(45):
            try:
                query('RETURN 1 AS ready')
                print('Neo4j ready')
                return
            except (URLError,RuntimeError,TimeoutError):
                time.sleep(1)
        raise RuntimeError('Neo4j not ready. Check docker compose logs.')
    elif args.command=='validate':
        validate(json.loads(DATA.read_text()))
        print('Dataset references, IDs, sources, and eligibility validated.')
    elif args.command=='load':
        print(json.dumps(load(),indent=2))
    elif args.command=='demo':
        rows=query(RETRIEVE,{'concerns':args.concerns})
        result={'concerns':args.concerns,'matches':rows,'note':'Matches show source-based project mappings, not eligibility decisions or evidence of effectiveness.'}
        (ROOT/'results'/'demo.json').write_text(json.dumps(result,indent=2)+'\n')
        print(json.dumps(result,indent=2))
    elif args.command=='check':
        check()
    else:
        export_browser()

if __name__=='__main__':
    try:
        main()
    except (RuntimeError,ValueError,URLError,TimeoutError) as exc:
        print('Error: '+str(exc),file=sys.stderr)
        sys.exit(1)
