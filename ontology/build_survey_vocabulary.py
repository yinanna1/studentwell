"""Export the existing survey variable taxonomy as a separate OWL/SKOS vocabulary."""
import json
from pathlib import Path
from urllib.parse import quote
import xml.etree.ElementTree as E
ROOT=Path(__file__).resolve().parent.parent
N={'rdf':'http://www.w3.org/1999/02/22-rdf-syntax-ns#','rdfs':'http://www.w3.org/2000/01/rdf-schema#','owl':'http://www.w3.org/2002/07/owl#','skos':'http://www.w3.org/2004/02/skos/core#','sv':'https://example.org/studentwell/survey#'}
for k,v in N.items():E.register_namespace(k,v)
def tag(n):a,b=n.split(':');return '{'+N[a]+'}'+b
def elem(parent,n,text=None,resource=None,**attrs):
 if resource:attrs[tag('rdf:resource')]=resource
 e=E.SubElement(parent,tag(n),attrs)
 if text is not None:e.text=str(text)
 return e
D=json.loads((ROOT/'data/taxonomy/survey-taxonomy.json').read_text())
lexicon=json.loads((ROOT/'ontology/survey-concern-vocabulary.json').read_text())
by_field={entry['field']:entry for entry in lexicon['entries']}
variables={entry['field']:entry for entry in D['variables']}
for field, entry in by_field.items():
 assert variables[field]['codebook_row']==entry['codebook_row']
 assert variables[field]['name']==entry['source_item']
r=E.Element(tag('rdf:RDF'));base=N['sv']
def obj(kind,iri):return elem(r,kind,**{tag('rdf:about'):iri})
def label(o,t):elem(o,'rdfs:label',t,**{'{http://www.w3.org/XML/1998/namespace}lang':'en'})
def ind(iri,cls,t):
 o=obj('owl:NamedIndividual',iri);elem(o,'rdf:type',resource=base+cls);label(o,t);return o
def uri(kind,key):return base+kind+'-'+quote(key,safe='')
o=obj('owl:Ontology',base[:-1]);label(o,'StudentWell survey vocabulary');elem(o,'owl:versionInfo','1.0 draft');elem(o,'rdfs:comment','Project-defined grouping of the spring-2022 codebook. Development namespace. This vocabulary contains no survey response records and makes no diagnosis or service-effectiveness assertions.');elem(o,'rdfs:seeAlso',resource='https://doi.org/'+D['source_doi'])
for c in ['SurveyVariable','ProjectTrack','SourceConstruct']:
 o=obj('owl:Class',base+c);label(o,c)
 if c!='SurveyVariable':elem(o,'rdfs:subClassOf',resource=N['skos']+'Concept')
obj('owl:Class',N['skos']+'Concept');obj('owl:Class',N['skos']+'ConceptScheme')
for k in ['prefLabel','definition','scopeNote','notation']:obj('owl:AnnotationProperty',N['skos']+k)
for k in ['inScheme','broader']:obj('owl:ObjectProperty',N['skos']+k)
for k in ['sourceField','responseOptions','codebookRow','neo4jId','searchKeyword','mappingBasis','reviewedTopic','studentExpression','demoRoute']:obj('owl:AnnotationProperty',base+k)
for name,dom,ran in [('inTrack','SurveyVariable','ProjectTrack'),('sourceConstruct','SurveyVariable','SourceConstruct')]:
 o=obj('owl:ObjectProperty',base+name);label(o,name);elem(o,'rdfs:domain',resource=base+dom);elem(o,'rdfs:range',resource=base+ran)
scheme=obj('owl:NamedIndividual',base+'Vocabulary');elem(scheme,'rdf:type',resource=N['skos']+'ConceptScheme');label(scheme,'StudentWell survey concepts')
for t in D['tracks']:
 o=ind(uri('track',t['id']),'ProjectTrack',t['name']);elem(o,'skos:prefLabel',t['name']);elem(o,'skos:definition',t['definition']);elem(o,'skos:inScheme',resource=base+'Vocabulary');elem(o,'sv:neo4jId',t['id']);elem(o,'skos:scopeNote','Draft project navigation category. Not a validated scale or student classification.')
 for keyword in t.get('search_keywords',t.get('alt_labels',[])):elem(o,'sv:searchKeyword',keyword)
# Exact source construct IDs are preserved even when the source's label has a typo.
constructs={c['id']:c['name'] for c in D['constructs']}
constructs.update({'background':'Background','administration':'Survey administration','purku':'Lifting COVID-19 restrictions'})
for cid in sorted({v['source_construct'] for v in D['variables']}):
 o=ind(uri('construct',cid),'SourceConstruct',constructs[cid]);elem(o,'skos:prefLabel',constructs[cid]);elem(o,'skos:notation',cid);elem(o,'skos:inScheme',resource=base+'Vocabulary')
for v in D['variables']:
 o=ind(uri('variable',v['field']),'SurveyVariable',v['name']);elem(o,'sv:sourceField',v['field']);elem(o,'sv:neo4jId',v['id']);elem(o,'sv:responseOptions',v['response_options']);elem(o,'sv:codebookRow',v['codebook_row']);elem(o,'sv:mappingBasis',v['mapping_basis']);elem(o,'sv:inTrack',resource=uri('track',v['track_id']));elem(o,'sv:sourceConstruct',resource=uri('construct',v['source_construct']))
 if v['field'] in by_field:
  entry=by_field[v['field']]
  elem(o,'sv:reviewedTopic',entry['label'])
  elem(o,'sv:demoRoute',entry['route'] or 'Survey context only')
  for phrase in entry['phrases']:
   elem(o,'sv:studentExpression',phrase)
E.indent(r);path=ROOT/'ontology/StudentWell-Survey-Vocabulary.owl';E.ElementTree(r).write(path,encoding='utf-8',xml_declaration=True)
# Export checks: a single category per field, all source constructs and tracks resolve.
back=E.parse(path).getroot();individuals=back.findall(tag('owl:NamedIndividual'));allids={x.get(tag('rdf:about')) for x in individuals}
counts={c:sum(any(y.get(tag('rdf:resource'))==base+c for y in x.findall(tag('rdf:type'))) for x in individuals) for c in ['SurveyVariable','ProjectTrack','SourceConstruct']}
assert counts['SurveyVariable']==158 and counts['ProjectTrack']==8
for x in individuals:
 for prop in ['sv:inTrack','sv:sourceConstruct']:
  for y in x.findall(tag(prop)):assert y.get(tag('rdf:resource')) in allids
report={'passed':True,'counts':counts,'checks':['RDF/XML parses','158 variables and 8 tracks','all category and construct links resolve'],'reasoner_checked':False,'response_records_exported':0,'reviewed_topics':len(by_field),'student_expressions':sum(len(entry['phrases']) for entry in by_field.values())}
(ROOT/'ontology/survey-vocabulary-check.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
