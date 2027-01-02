-- Each row returned to the browser is one served impression.
-- LEFT JOIN keeps results that received no click in the denominator.
SELECT s.mode, i.position,
       count(*) AS impressions,
       count(c.clicked_at) AS clicks,
       round(100.0 * count(c.clicked_at) / count(*), 2) AS ctr_pct
FROM stayrank_impressions i
JOIN stayrank_searches s USING (search_id)
LEFT JOIN stayrank_clicks c USING (search_id, listing_id)
GROUP BY s.mode, i.position
ORDER BY s.mode, i.position;
