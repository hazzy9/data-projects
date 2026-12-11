-- 02. One-row-per-pair summary for the 10 core visibility gaps.
-- A gap is a core question where Illiyoon was mentioned in at most one of three runs on that platform (question-level rates from 01).
-- Competitors are tracked brand-table entries; cited domains are top fiveby distinct citing runs, including ties.

WITH targets AS (
    SELECT 'chatgpt' AS platform, 'U03' AS query_id UNION ALL
    SELECT 'chatgpt', 'U04' UNION ALL SELECT 'chatgpt', 'U05' UNION ALL
    SELECT 'chatgpt', 'U07' UNION ALL SELECT 'chatgpt', 'U11' UNION ALL
    SELECT 'chatgpt', 'U12' UNION ALL SELECT 'chatgpt', 'U19' UNION ALL
    SELECT 'gemini', 'U04' UNION ALL SELECT 'gemini', 'U05' UNION ALL
    SELECT 'gemini', 'U12'
),
label_flags AS (
    SELECT run_id,
           MAX(CASE WHEN brand_id = 'B01' THEN 1 ELSE 0 END) AS illiyoon_mentioned,
           MAX(CASE WHEN brand_id = 'B01'
                     AND rec_code IN ('direct', 'type_example')
                    THEN 1 ELSE 0 END) AS illiyoon_recommended
    FROM labels GROUP BY run_id
),
target_runs AS (
    SELECT r.run_id, r.platform, r.query_id,
           COALESCE(lf.illiyoon_mentioned, 0) AS illiyoon_mentioned,
           COALESCE(lf.illiyoon_recommended, 0) AS illiyoon_recommended
    FROM runs r
    JOIN targets t ON LOWER(r.platform) = t.platform AND r.query_id = t.query_id
    LEFT JOIN label_flags lf ON r.run_id = lf.run_id
    WHERE r.status = 'ok'
),
target_counts AS (
    SELECT platform, query_id, COUNT(DISTINCT run_id) AS successful_runs,
           SUM(illiyoon_mentioned) AS illiyoon_mention_runs,
           SUM(illiyoon_recommended) AS illiyoon_recommendation_runs
    FROM target_runs GROUP BY platform, query_id
),
competitor_counts AS (
    SELECT tr.platform, tr.query_id, b.name_ko AS competitor_brand,
           COUNT(DISTINCT tr.run_id) AS mention_runs,
           COUNT(DISTINCT CASE WHEN l.rec_code IN ('direct', 'type_example')
                               THEN tr.run_id END) AS recommendation_runs
    FROM target_runs tr
    JOIN labels l ON tr.run_id = l.run_id
    JOIN brands b ON l.brand_id = b.brand_id
    WHERE l.brand_id <> 'B01' AND l.brand_id <> 'other'
    GROUP BY tr.platform, tr.query_id, b.brand_id, b.name_ko
),
competitor_text AS (
    SELECT platform, query_id,
           GROUP_CONCAT(
               competitor_brand || ' (mention ' || mention_runs || '/' || successful_runs ||
               ', recommended ' || recommendation_runs || '/' || successful_runs || ')',
               '; '
           ) AS tracked_competitors
    FROM (
        SELECT cc.*, tc.successful_runs
        FROM competitor_counts cc
        JOIN target_counts tc USING (platform, query_id)
        ORDER BY cc.recommendation_runs DESC, cc.mention_runs DESC, cc.competitor_brand
    )
    GROUP BY platform, query_id
),
domain_counts AS (
    SELECT tr.platform, tr.query_id, c.domain,
           COUNT(DISTINCT tr.run_id) AS citing_runs
    FROM target_runs tr
    JOIN citations c ON tr.run_id = c.run_id
    WHERE c.domain IS NOT NULL AND TRIM(c.domain) <> ''
    GROUP BY tr.platform, tr.query_id, c.domain
),
ranked_domains AS (
    SELECT *,
           DENSE_RANK() OVER (
               PARTITION BY platform, query_id ORDER BY citing_runs DESC
           ) AS domain_rank
    FROM domain_counts
),
domain_text AS (
    SELECT platform, query_id,
           GROUP_CONCAT(domain || ' (' || citing_runs || '/' || successful_runs || ')',
                        '; ') AS top_cited_domains
    FROM (
        SELECT rd.platform, rd.query_id, rd.domain, rd.citing_runs, tc.successful_runs
        FROM ranked_domains rd
        JOIN target_counts tc USING (platform, query_id)
        WHERE rd.domain_rank <= 5
        ORDER BY rd.domain_rank, rd.domain
    )
    GROUP BY platform, query_id
)
SELECT tc.platform, tc.query_id, q.text AS question, q.area,
       tc.successful_runs, tc.illiyoon_mention_runs,
       tc.illiyoon_recommendation_runs,
       COALESCE(ct.tracked_competitors, 'No tracked competitor labels') AS tracked_competitors,
       COALESCE(dt.top_cited_domains, 'No citation domains recorded') AS top_cited_domains
FROM target_counts tc
LEFT JOIN queries q ON tc.query_id = q.query_id
LEFT JOIN competitor_text ct ON tc.platform = ct.platform AND tc.query_id = ct.query_id
LEFT JOIN domain_text dt ON tc.platform = dt.platform AND tc.query_id = dt.query_id
ORDER BY tc.platform, tc.query_id;
