-- Input contract: one pre-launch baseline + consecutive end-of-day snapshots.
CREATE VIEW IF NOT EXISTS increments AS
WITH history AS (
 SELECT *, LAG(views) OVER(PARTITION BY video ORDER BY day) AS prev,
 LAG(day) OVER(PARTITION BY video ORDER BY day) AS prev_day
 FROM snapshots
)
SELECT day,video,views-prev AS new_views,prev_day FROM history WHERE prev IS NOT NULL;

-- One basket per order before joining refunds. Values are integer cents.
CREATE VIEW IF NOT EXISTS baskets AS
WITH sales AS (
 SELECT order_id,MIN(day) day,MIN(code) code,SUM(cents) gross,
 MAX(sku='cloud') cloud,MAX(sku='matcha') matcha
 FROM lines GROUP BY order_id
), adjustments AS (
 SELECT order_id,SUM(cents) refund FROM refunds GROUP BY order_id
)
SELECT s.*,COALESCE(a.refund,0) refund, gross-COALESCE(a.refund,0) net
FROM sales s LEFT JOIN adjustments a USING(order_id);

-- Anonymous surveys stay separate until all three sources have the same grain.
CREATE VIEW IF NOT EXISTS report AS
WITH traffic AS (
 SELECT day,campaign,SUM(new_views) views FROM increments JOIN mapping USING(video)
 GROUP BY day,campaign
), pos AS (
 SELECT day,campaign,COUNT(*) orders,SUM(gross) gross_cents,SUM(refund) refund_cents,
 SUM(net) net_cents,SUM(cloud*matcha) paired,SUM(cloud OR matcha) eligible
 FROM baskets JOIN mapping USING(code) GROUP BY day,campaign
), survey AS (
 SELECT day,campaign,COUNT(*) responses,SUM(answer='pair') prefer_pair
 FROM answers GROUP BY day,campaign
), keys AS (
 SELECT day,campaign FROM traffic UNION SELECT day,campaign FROM pos
 UNION SELECT day,campaign FROM survey
)
SELECT k.day,k.campaign,t.views,COALESCE(p.orders,0) orders,
 COALESCE(gross_cents,0) gross_cents,COALESCE(refund_cents,0) refund_cents,
 COALESCE(net_cents,0) net_cents,paired,eligible,
 ROUND(100.0*paired/NULLIF(eligible,0),2) pair_pct,
 responses,ROUND(100.0*prefer_pair/NULLIF(responses,0),2) survey_pair_pct
FROM keys k LEFT JOIN traffic t USING(day,campaign)
LEFT JOIN pos p USING(day,campaign) LEFT JOIN survey s USING(day,campaign);
