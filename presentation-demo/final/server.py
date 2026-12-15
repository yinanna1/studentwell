"""Local StudentWell GraphRAG demonstration."""
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from time import perf_counter
from urllib.error import URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen

from neo4j import GraphDatabase
from neo4j.exceptions import DriverError, Neo4jError

from render_page import render_page

ROOT = Path(__file__).resolve().parent
MODEL_URL = 'http://127.0.0.1:18089/v1/chat/completions'
CONCERNS = {'Writing difficulty', 'Academic difficulty', 'Social isolation', 'Mental health support'}
QUERY = """
MATCH (c:SWConcern)<-[:MAPS_CONCERN]-(m:SWMapping)-[:MAPS_SERVICE]->(s:SWService)
MATCH (m)-[:SUPPORTED_BY]->(src:SWSource)
WHERE c.name = $concern AND m.review_status = 'prototype_reviewed'
  AND ($concern <> 'Academic difficulty' OR s.name = 'Peer Tutoring')
RETURN s.name AS service, m.rationale AS reason,
       coalesce(s.eligibility, 'Check with the provider.') AS eligibility,
       src.url AS source
ORDER BY service
"""


def compose_reply(concern, rows):
    evidence = [{k: row[k] for k in ('service', 'reason')} for row in rows]
    payload = {
        'messages': [
            {'role': 'system', 'content': (
                'Write one short, plain English sentence suggesting a service for the concern. '
                'Use an exact service name from the evidence. Use only supplied facts. '
                'Do not mention eligibility, URLs, treatment, booking details, or outcomes.'
            )},
            {'role': 'user', 'content': json.dumps({'concern': concern, 'evidence': evidence})}
        ],
        'temperature': 0,
        'max_tokens': 85,
        'stream': False,
    }
    req = Request(MODEL_URL, json.dumps(payload).encode(),
                  {'Content-Type': 'application/json'})
    with urlopen(req, timeout=15) as response:
        sentence = json.load(response)['choices'][0]['message']['content'].strip()
    if (not sentence or len(sentence) > 330 or '://' in sentence
            or not any(row['service'].lower() in sentence.lower() for row in rows)):
        raise ValueError('Generated reply did not pass the service-name check.')
    return sentence


class App(BaseHTTPRequestHandler):
    def send_payload(self, status, content, kind):
        self.send_response(status)
        self.send_header('Content-Type', kind)
        self.send_header('Content-Length', str(len(content)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.end_headers()
        self.wfile.write(content)

    def send_json(self, status, record):
        self.send_payload(status, json.dumps(record).encode(), 'application/json')

    def do_GET(self):
        if self.path != '/':
            self.send_error(404)
            return
        page = render_page([])
        self.send_payload(200, page.encode(), 'text/html; charset=utf-8')

    def do_POST(self):
        if self.path != '/api/lookup':
            self.send_error(404)
            return
        if self.headers.get('Origin') not in {None, f'http://{self.headers.get("Host")}'}:
            self.send_json(403, {'error': 'Open the local demo directly.'})
            return
        try:
            length = int(self.headers.get('Content-Length', 0))
            if not 0 < length <= 512:
                raise ValueError
            concern = json.loads(self.rfile.read(length))['concern']
            if not isinstance(concern, str) or concern not in CONCERNS:
                raise ValueError
        except (ValueError, KeyError, TypeError):
            self.send_json(400, {'error': 'Choose a known concern.'})
            return

        started = perf_counter()
        try:
            with self.server.driver.session() as session:
                rows = [row.data() for row in session.run(QUERY, concern=concern)]
        except (DriverError, Neo4jError, OSError) as exc:
            self.log_error('Graph lookup failed: %s', exc)
            self.send_json(503, {'error': 'PuppyGraph is unavailable. Use the offline demo if needed.'})
            return
        rows = [row for row in rows if row['source'] and urlparse(row['source']).scheme == 'https']
        graph_ms = round((perf_counter() - started) * 1000)
        reply = None
        if rows and concern != 'Mental health support':
            try:
                reply = compose_reply(concern, rows)
            except (URLError, OSError, ValueError, KeyError, TypeError, IndexError) as exc:
                self.log_error('Model reply unavailable: %s', exc)
        self.send_json(200, {'matches': rows, 'reply': reply, 'graph_ms': graph_ms,
                             'total_ms': round((perf_counter() - started) * 1000)})


if __name__ == '__main__':
    auth = ('puppygraph', os.environ['STUDENTWELL_GRAPH_PASSWORD'])
    with GraphDatabase.driver('bolt://127.0.0.1:18687', auth=auth,
                              connection_timeout=4, connection_acquisition_timeout=5) as driver:
        with ThreadingHTTPServer(('127.0.0.1', 18780), App) as server:
            server.driver = driver
            print('StudentWell is ready at http://127.0.0.1:18780', flush=True)
            server.serve_forever()
