// CQ1 SUMMARY: Whole dataset and the explicitly selected ratings 4-6 group. Table view.
MATCH (:SWSurveyWave {id:'helsinki-2022-spring'})-[:HAS_RESPONSE]->(r:SWSurveyResponse)-[b:ANSWERED]->(:SWSurveyItem {field:'burnout_1'})
MATCH (r)-[u:ANSWERED]->(:SWSurveyItem {field:'palvelu_6'})
RETURN count(*) AS total_records,
 count(b.value) AS valid_ratings,
 sum(CASE WHEN b.is_missing THEN 1 ELSE 0 END) AS missing_ratings,
 sum(CASE WHEN b.value IN [4,5,6] THEN 1 ELSE 0 END) AS ratings_4_6_group,
 sum(CASE WHEN b.value IN [4,5,6] AND u.value=1 THEN 1 ELSE 0 END) AS group_unmet_support,
 sum(CASE WHEN b.value IN [4,5,6] AND u.is_missing THEN 1 ELSE 0 END) AS group_support_unknown;
