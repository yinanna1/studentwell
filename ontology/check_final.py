"""Validate the OWL mapping, infer its type, and run the writing support CQ."""
import json
from pathlib import Path

from owlrl import DeductiveClosure, OWLRL_Semantics
from pyshacl import validate
from rdflib import Graph, Namespace, RDF

ROOT = Path(__file__).resolve().parent
sw = Namespace('https://example.org/studentwell#')
owl = ROOT / 'StudentWell.owl'
shapes = Graph().parse(ROOT / "StudentWell-shapes.ttl")
graph = Graph().parse(owl)
assert validate(graph, shacl_graph=shapes)[0], 'Existing mapping must conform'
graph.remove((sw.WritingSupportMapping, sw.supportedBy, None))
assert not validate(graph, shacl_graph=shapes)[0], 'Missing provenance must fail'
graph = Graph().parse(owl)
typing = (sw.WritingSupportMapping, RDF.type, sw.SourceBackedMapping)
assert typing not in graph
DeductiveClosure(OWLRL_Semantics).expand(graph)
assert typing in graph
rows = [{k: str(v) for k,v in row.asdict().items()}
        for row in graph.query((ROOT / 'writing-support.rq').read_text())]
assert len(rows) == 1 and rows[0]['source'].startswith('https://')
print(json.dumps({'shacl_conforms': True, 'missing_source_rejected': True,
                  'source_backed_type_inferred': True, 'sparql_rows': rows}, indent=2))
