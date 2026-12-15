MATCH (concern:SWConcern {name:'Writing difficulty'})
      <-[:MAPS_CONCERN]-(mapping:SWMapping)-[:MAPS_SERVICE]->(service:SWService)
WHERE mapping.review_status = 'prototype_reviewed'
MATCH (mapping)-[:SUPPORTED_BY]->(source:SWSource)
RETURN service.name AS service, service.provider AS provider,
       service.eligibility AS eligibility, service.eligibility_status AS eligibility_status,
       mapping.rationale AS reason, source.url AS source;
