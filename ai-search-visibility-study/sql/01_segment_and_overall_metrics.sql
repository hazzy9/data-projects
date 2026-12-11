-- 01. Illiyoon mention and recommendation rates by segment and overall.
-- Code used: SQLite. 
-- Primary metric: unweighted mean of question-level rates.
-- Secondary metric: pooled rate across successful runs.

WITH label_flags AS (
    SELECT run_id,
           MAX(CASE WHEN brand_id = 'B01' THEN 1 ELSE 0 END) AS illiyoon_mentioned,
           MAX(CASE WHEN brand_id = 'B01'
                     AND rec_code IN ('direct', 'type_example')
                    THEN 1 ELSE 0 END) AS illiyoon_recommended
    FROM labels
    GROUP BY run_id
),
run_level AS (
    SELECT r.platform,
           CASE
             WHEN r.query_id IN ('U01','U02','U03','U04','U05','U06','U07',
                                 'U08','U09','U10','U11','U12','U19','U20') THEN 'core'
             WHEN r.query_id IN ('U13','U14','U15') THEN 'baby'
             WHEN r.query_id IN ('U16','U17','U18') THEN 'men'
           END AS segment,
           r.query_id, r.run_id,
           COALESCE(lf.illiyoon_mentioned, 0) AS mentioned,
           COALESCE(lf.illiyoon_recommended, 0) AS recommended
    FROM runs r
    LEFT JOIN label_flags lf ON r.run_id = lf.run_id
    WHERE r.status = 'ok'
      AND r.query_id IN ('U01','U02','U03','U04','U05','U06','U07','U08','U09','U10',
                         'U11','U12','U13','U14','U15','U16','U17','U18','U19','U20')
),
question_level AS (
    SELECT platform, segment, query_id,
           COUNT(DISTINCT run_id) AS total_runs,
           SUM(mentioned) AS mention_runs,
           SUM(recommended) AS recommendation_runs,
           1.0 * SUM(mentioned) / COUNT(DISTINCT run_id) AS mention_rate,
           1.0 * SUM(recommended) / COUNT(DISTINCT run_id) AS recommendation_rate
    FROM run_level
    GROUP BY platform, segment, query_id
),
segment_results AS (
    SELECT platform, segment, COUNT(*) AS question_count,
           ROUND(100.0 * AVG(mention_rate), 1) AS mean_mention_rate_pct,
           ROUND(100.0 * AVG(recommendation_rate), 1) AS mean_recommendation_rate_pct,
           SUM(total_runs) AS total_successful_runs,
           ROUND(100.0 * SUM(mention_runs) / NULLIF(SUM(total_runs), 0), 1) AS pooled_mention_rate_pct,
           ROUND(100.0 * SUM(recommendation_runs) / NULLIF(SUM(total_runs), 0), 1) AS pooled_recommendation_rate_pct
    FROM question_level
    GROUP BY platform, segment
),
overall_results AS (
    SELECT platform, 'overall' AS segment, COUNT(*) AS question_count,
           ROUND(100.0 * AVG(mention_rate), 1) AS mean_mention_rate_pct,
           ROUND(100.0 * AVG(recommendation_rate), 1) AS mean_recommendation_rate_pct,
           SUM(total_runs) AS total_successful_runs,
           ROUND(100.0 * SUM(mention_runs) / NULLIF(SUM(total_runs), 0), 1) AS pooled_mention_rate_pct,
           ROUND(100.0 * SUM(recommendation_runs) / NULLIF(SUM(total_runs), 0), 1) AS pooled_recommendation_rate_pct
    FROM question_level
    GROUP BY platform
)
SELECT * FROM segment_results
UNION ALL
SELECT * FROM overall_results
ORDER BY platform, segment;

-- For bootstrap input, run the same CTEs through question_level and select:
-- SELECT platform, segment, query_id, mention_rate, recommendation_rate
-- FROM question_level ORDER BY platform, segment, query_id;
