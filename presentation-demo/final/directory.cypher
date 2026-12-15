MATCH (concern:SWConcern)<-[:MAPS_CONCERN]-(mapping:SWMapping)-[:MAPS_SERVICE]->(service:SWService)
MATCH (mapping)-[:SUPPORTED_BY]->(source:SWSource)
WHERE mapping.review_status = 'prototype_reviewed'
RETURN concern.name AS concern, service.name AS service_name,
       service.name AS service, mapping.rationale AS reason,
       coalesce(service.eligibility, 'Check with the provider.') AS eligibility,
       source.url AS source
ORDER BY concern, service_name
