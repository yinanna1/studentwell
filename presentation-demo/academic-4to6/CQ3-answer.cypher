// CQ3. Which existing directory services match academic difficulty, and why?
// Separate curated service directory, not a recommendation inferred from survey answers.
MATCH (c:SWConcern {id:'academic-difficulty'})<-[:MAPS_CONCERN]-(m:SWMapping)-[:MAPS_SERVICE]->(s:SWService)
MATCH (m)-[:SUPPORTED_BY]->(src:SWSource)
MATCH (d:SWDepartment)-[:PROVIDES]->(s)
WHERE m.review_status='prototype_reviewed'
RETURN s.id AS service_id,s.name AS service,d.name AS provider,
 s.eligibility AS eligibility,s.eligibility_status AS eligibility_status,
 m.id AS mapping_id,m.basis AS mapping_basis,m.rationale AS explanation,src.url AS source
ORDER BY service_id;
