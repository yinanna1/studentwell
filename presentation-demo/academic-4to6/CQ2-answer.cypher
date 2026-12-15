// CQ2 ANSWER: Reported service use among the same ratings 4-6 group. Table view.
MATCH (:SWSurveyWave {id:'helsinki-2022-spring'})-[:HAS_RESPONSE]->(r:SWSurveyResponse)-[b:ANSWERED]->(:SWSurveyItem {field:'burnout_1'})
WHERE b.value IN [4,5,6]
MATCH (r)-[u:ANSWERED]->(i:SWSurveyItem)-[:ABOUT_CATEGORY]->(c:SWSurveyServiceCategory)
WHERE i.kind='service_use'
RETURN c.name AS service_category,
 sum(CASE WHEN u.value=1 THEN 1 ELSE 0 END) AS reported_use,
 sum(CASE WHEN u.value=0 THEN 1 ELSE 0 END) AS explicit_no,
 sum(CASE WHEN u.is_missing THEN 1 ELSE 0 END) AS unknown,
 count(*) AS cohort
ORDER BY reported_use DESC;
