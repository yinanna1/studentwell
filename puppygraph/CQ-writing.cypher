MATCH path=(concern:SWConcern {name:'Writing difficulty'})
      <-[:MAPS_CONCERN]-(mapping:SWMapping)-[:MAPS_SERVICE]->(service:SWService)
WHERE mapping.review_status = 'prototype_reviewed'
MATCH evidence=(mapping)-[:SUPPORTED_BY]->(source:SWSource)
RETURN path, evidence;
