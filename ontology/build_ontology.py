"""Build the editable StudentWell starter ontology with Python's stdlib."""
from pathlib import Path
import json
from xml.etree import ElementTree as E

ROOT=Path(__file__).resolve().parent
NS={'rdf':'http://www.w3.org/1999/02/22-rdf-syntax-ns#','rdfs':'http://www.w3.org/2000/01/rdf-schema#','owl':'http://www.w3.org/2002/07/owl#','xsd':'http://www.w3.org/2001/XMLSchema#','skos':'http://www.w3.org/2004/02/skos/core#','sw':'https://example.org/studentwell#'}
for p,u in NS.items(): E.register_namespace(p,u)
def q(v):
 p,n=v.split(':',1);return '{'+NS[p]+'}'+n
def uri(v):
 return NS[v.split(':')[0]]+v.split(':')[1] if v.split(':')[0] in NS else v
root=E.Element(q('rdf:RDF'))
def entity(kind,name):return E.SubElement(root,q(kind),{q('rdf:about'):uri(name)})
def resource(e,p,o):return E.SubElement(e,q(p),{q('rdf:resource'):uri(o)})
def literal(e,p,text,lang=None):
 a={'{http://www.w3.org/XML/1998/namespace}lang':lang} if lang else {}
 if p=='sw:sourceURL': a[q('rdf:datatype')]=uri('xsd:anyURI')
 E.SubElement(e,q(p),a).text=text
onto=entity('owl:Ontology','https://example.org/studentwell')
literal(onto,'rdfs:label','StudentWell KG ontology','en')
literal(onto,'owl:versionInfo','0.1 design-stage starter')
literal(onto,'rdfs:comment','OWL schema and a project-defined SKOS vocabulary. No causal assertions or clinical recommendations. Example namespace must be replaced with a durable project namespace before publication. SKOS terms are reused without importing the complete SKOS ontology.','en')
classes={
 'ControlledConcept':('skos:Concept','A named concept in the project vocabulary.'),
 'ConcernConcept':('sw:ControlledConcept','A concept representing a stated student concern.'),
 'MeasuredConstruct':('sw:ControlledConcept','A concept represented by documented survey items. Not a diagnosis.'),
 'SupportService':(None,'A support offering, with institution-specific scope and eligibility.'),
 'ProvidingUnit':(None,'An organization or unit that provides a service.'),
 'ServiceMapping':(None,'An evidence-bearing project assertion linking a concern concept and service.'),
 'SourceDocument':(None,'A document supporting a fact or mapping.'),
 'SurveyDataset':(None,'A published collection of survey observations.'),
 'SurveyWave':(None,'One survey round. It need not track the same people as another wave.'),
 'SurveyResponse':(None,'One anonymous response record in a survey wave, not a persistent student identity.'),
 'SurveyItem':(None,'A documented question or item in a particular survey wave.'),
 'Answer':(None,'An observation linking a response record to a survey item, including missingness.'),
 'ServiceCategory':(None,'A survey-defined service category, distinct from a specific directory service.'),
 'SourceBackedMapping':('sw:ServiceMapping','A service mapping supported by at least one source document.')}
entity('owl:Class','skos:Concept')
for name,(parent,definition) in classes.items():
 e=entity('owl:Class','sw:'+name);literal(e,'rdfs:label',name,'en');literal(e,'rdfs:comment',definition,'en')
 if parent:resource(e,'rdfs:subClassOf',parent)
properties={
 'provides':('ProvidingUnit','SupportService'),
 'mapsConcern':('ServiceMapping','ConcernConcept'),
 'mapsService':('ServiceMapping','SupportService'),
 'supportedBy':('ServiceMapping','SourceDocument'),
 'documentedBy':('SupportService','SourceDocument'),
 'hasWave':('SurveyDataset','SurveyWave'),
 'hasResponse':('SurveyWave','SurveyResponse'),
 'includesItem':('SurveyWave','SurveyItem'),
 'measuresConstruct':('SurveyItem','MeasuredConstruct'),
 'aboutCategory':('SurveyItem','ServiceCategory'),
 'hasAnswer':('SurveyResponse','Answer'),
 'answersItem':('Answer','SurveyItem')}
for name,(domain,range_) in properties.items():
 e=entity('owl:ObjectProperty','sw:'+name);resource(e,'rdfs:domain','sw:'+domain);resource(e,'rdfs:range','sw:'+range_)
for prop in ['prefLabel','altLabel','definition','scopeNote']:
 entity('owl:AnnotationProperty','skos:'+prop)
for prop in ['broader','related']:
 e=entity('owl:ObjectProperty','skos:'+prop);resource(e,'rdfs:domain','skos:Concept');resource(e,'rdfs:range','skos:Concept')
 if prop=='related':resource(e,'rdf:type','owl:SymmetricProperty')
for name,range_ in [('sourceURL','anyURI'),('rationale','string'),('eligibilityText','string'),('reviewStatus','string'),('rawValue','string'),('numericValue','decimal'),('isMissing','boolean'),('neo4jID','string')]:
 e=entity('owl:DatatypeProperty','sw:'+name);resource(e,'rdfs:range','xsd:'+range_)
# An actual OWL class definition: ServiceMapping AND supportedBy SOME SourceDocument.
e=entity('owl:Class','sw:SourceBackedMapping');eq=E.SubElement(e,q('owl:equivalentClass'));cl=E.SubElement(eq,q('owl:Class'));intersection=E.SubElement(cl,q('owl:intersectionOf'),{q('rdf:parseType'):'Collection'})
E.SubElement(intersection,q('rdf:Description'),{q('rdf:about'):uri('sw:ServiceMapping')})
restriction=E.SubElement(intersection,q('owl:Restriction'));resource(restriction,'owl:onProperty','sw:supportedBy');resource(restriction,'owl:someValuesFrom','sw:SourceDocument')
concepts=[
 ('AcademicDifficulty','Academic difficulty',['Academic struggles'],'Difficulty with academic tasks or progress. A broad project concern, not a clinical condition.',['ConcernConcept'],None,'academic-difficulty'),
 ('WritingDifficulty','Writing difficulty',['Difficulty with writing assignments'],'Difficulty completing or developing writing tasks.',['ConcernConcept'],'AcademicDifficulty','writing-difficulty'),
 ('SocialIsolation','Social isolation',[],'Limited social contact or interaction. Kept distinct from the subjective experience of loneliness.',['ConcernConcept'],None,'social-isolation'),
 ('Loneliness','Loneliness',['Feeling lonely'],'The subjective experience of insufficient desired social connection.',['ConcernConcept','MeasuredConstruct'],None,None),
 ('SocialRelatedness','Social relatedness',[],'A sense of belonging and connection as represented by the survey item group.',['MeasuredConstruct'],None,None),
 ('BurnoutAndWorkaholism','School burnout and workaholism',[],'The survey codebook item-group label. It does not mean every item forms one validated total score.',['MeasuredConstruct'],None,None),
 ('SupportUseAndNeeds','Service use and support needs',[],'The survey group includes service-use, unmet-support, and non-use questions.',['MeasuredConstruct'],None,None),
 ('PerceivedHelpfulness','Perceived service helpfulness',[],'Respondents’ subjective helpfulness ratings. This is not a causal effectiveness measure.',['MeasuredConstruct'],None,None)]
mental_health = json.loads((ROOT / 'mental-health-vocabulary.json').read_text())
concepts.append(('MentalHealthSupport', mental_health['label'],
                 [term for term in mental_health['aliases'] + mental_health['shorthand']
                  if term != mental_health['label']],
                 mental_health['definition'], ['ConcernConcept'], None, mental_health['id']))
for name,label,alts,definition,types,broader,graphid in concepts:
 e=entity('owl:NamedIndividual','sw:'+name)
 for typ in types:resource(e,'rdf:type','sw:'+typ)
 literal(e,'rdfs:label',label,'en');literal(e,'skos:prefLabel',label,'en');literal(e,'skos:definition',definition,'en')
 literal(e,'skos:scopeNote','Project working definition. Review against source instruments and instructor feedback before finalizing.','en')
 for alt in alts:literal(e,'skos:altLabel',alt,'en')
 if broader:resource(e,'skos:broader','sw:'+broader)
 if graphid:literal(e,'sw:neo4jID',graphid)
e=entity('owl:NamedIndividual','sw:Loneliness');resource(e,'skos:related','sw:SocialIsolation');resource(e,'owl:differentFrom','sw:SocialIsolation')
# A small real example from the directory, without copying survey participants.
data=json.loads((ROOT.parent/'neo4j/data/services.json').read_text())
src=next(x for x in data['sources'] if x['id']=='src-writing')
e=entity('owl:NamedIndividual','sw:WritingSource');resource(e,'rdf:type','sw:SourceDocument');literal(e,'rdfs:label',src['title'],'en');literal(e,'sw:sourceURL',src['url'])
e=entity('owl:NamedIndividual','sw:WritingSupport');resource(e,'rdf:type','sw:SupportService');literal(e,'rdfs:label','Writing support','en');resource(e,'sw:documentedBy','sw:WritingSource')
e=entity('owl:NamedIndividual','sw:WritingSupportMapping');resource(e,'rdf:type','sw:ServiceMapping');resource(e,'sw:mapsConcern','sw:WritingDifficulty');resource(e,'sw:mapsService','sw:WritingSupport');resource(e,'sw:supportedBy','sw:WritingSource');literal(e,'sw:rationale','The source describes writing support. Inclusion does not establish effectiveness.');literal(e,'sw:reviewStatus','prototype_reviewed')
src = next(row for row in data['sources'] if row['id'] == 'src-campus-mental-health')
e = entity('owl:NamedIndividual', 'sw:CampusMentalHealthSource')
resource(e, 'rdf:type', 'sw:SourceDocument')
literal(e, 'rdfs:label', src['title'], 'en')
literal(e, 'sw:sourceURL', src['url'])
e = entity('owl:NamedIndividual', 'sw:CampusMentalHealthResources')
resource(e, 'rdf:type', 'sw:SupportService')
literal(e, 'rdfs:label', 'Campus mental health resources', 'en')
resource(e, 'sw:documentedBy', 'sw:CampusMentalHealthSource')
e = entity('owl:NamedIndividual', 'sw:MentalHealthSupportMapping')
resource(e, 'rdf:type', 'sw:ServiceMapping')
resource(e, 'sw:mapsConcern', 'sw:MentalHealthSupport')
resource(e, 'sw:mapsService', 'sw:CampusMentalHealthResources')
resource(e, 'sw:supportedBy', 'sw:CampusMentalHealthSource')
E.indent(root,space='  ')
path=ROOT/'StudentWell.owl';E.ElementTree(root).write(path,encoding='utf-8',xml_declaration=True)
# Structural verification only. Full OWL reasoner classification must run in Protégé.
r=E.parse(path).getroot();assert r.tag==q('rdf:RDF')
for p in r.findall(q('owl:ObjectProperty')):
 if p.get(q('rdf:about'),'').startswith(NS['sw']):
  assert p.find(q('rdfs:domain')) is not None and p.find(q('rdfs:range')) is not None
for name,*_ in concepts:
 found=[e for e in r.findall(q('owl:NamedIndividual')) if e.get(q('rdf:about'))==NS['sw']+name]
 assert sum(len(e.findall(q('skos:prefLabel'))) for e in found)==1
print('Saved StudentWell.owl. RDF/XML structure, domains/ranges, and preferred-label counts checked. OWL reasoner not run.')
