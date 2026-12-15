// CQ1 DISTRIBUTION: All ratings, including missing. Table view.
MATCH (:SWSurveyWave {id:'helsinki-2022-spring'})-[:HAS_RESPONSE]->(r)-[b:ANSWERED]->(:SWSurveyItem {field:'burnout_1'})
RETURN CASE WHEN b.is_missing THEN 'Missing' ELSE toString(b.value) END AS rating,
 count(*) AS records
ORDER BY rating;
